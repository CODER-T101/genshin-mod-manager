"""Make a mod that is too big for the old 3DMigoto loader (220000 vertices per character) fit.

  python fix_vertex_limit.py "<folder>" check      list mods over the limit (works on the whole skin mods folder)
  python fix_vertex_limit.py "<mod folder>"        fix one mod
  python fix_vertex_limit.py "<mod folder>" restore    put the original ini back, remove the files this script made
  python fix_vertex_limit.py "<mod folder>" clean      delete the original model files to save space (no way back)

Options:  --max-mm 1.0    most any point of the model may move (millimetres)

How it works: only the parts being worn are sent to the game, parts that can never be worn together share room,
and if that is not enough, points you cannot see are removed. Every toggle is tested before anything is installed.
Animated mods, mods with their own shaders and merged mods are refused.
Needs Node.js and numpy.
"""
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

LIMIT = 220000          # built into the loader: 8,800,000 bytes / 40 per vertex
TARGET = LIMIT - 100
BACKUP = ".pre_vertexfix.bak"
TAG = "VFix"            # every file this script makes has this in its name
HERE = Path(__file__).resolve().parent


class Refuse(Exception):
    """This mod cannot be fixed safely; the text says why."""


# ---------------------------------------------------------------- ini reading
def read_ini(path):
    with open(path, encoding="utf-8-sig", errors="surrogateescape", newline="") as f:
        return f.read().replace("\r\n", "\n")


def strip(line):
    return line.split(";", 1)[0].strip()


def sections(text):
    """[(lower name, name, [line numbers])]"""
    out = []
    for no, line in enumerate(text.split("\n")):
        s = strip(line)
        if s.startswith("[") and s.endswith("]"):
            out.append((s[1:-1].strip().lower(), s[1:-1].strip(), []))
        elif out and s:
            out[-1][2].append(no)
    return out


def key_value(s):
    k, _, v = s.partition("=")
    return k.strip().lower(), v.strip()


def walk(lines, numbers, stray=None):
    """Yield (line number, text, conditions); conditions = ((expression, True/False), ...).
    An extra 'endif' is ignored, as the loader does, and its line number is added to `stray`."""
    stack = []          # [earlier branches, current expression or None]
    for no in numbers:
        s = strip(lines[no])
        low = s.lower()
        m = re.match(r'(else\s+if|elif|if)\b\s*(.+)$', s, re.I)
        if m and m[1].lower() == "if":
            stack.append([[], m[2].strip()])
        elif m:
            if not stack:
                raise Refuse("an 'else if' without an 'if'")
            stack[-1] = [stack[-1][0] + [stack[-1][1]], m[2].strip()]
        elif low == "else":
            if not stack:
                raise Refuse("an 'else' without an 'if'")
            stack[-1] = [stack[-1][0] + [stack[-1][1]], None]
        elif low == "endif":
            if stack:
                stack.pop()
            elif stray is not None:
                stray.append(no)
        else:
            conds = []
            for earlier, now in stack:
                conds += [(e, False) for e in earlier]
                if now is not None:
                    conds.append((now, True))
            yield no, s, tuple(conds)
    if stack:
        raise Refuse("an 'if' without an 'endif' (run the leak check first)")


def equals(expr):
    """'$Top == 3' -> ('$top', 3.0)"""
    m = re.fullmatch(r'\(?\s*(\$[^\s=!<>&|()]+(?: [^\s=!<>&|()$]+)*)\s*==\s*(-?\d+(?:\.\d+)?)\s*\)?', expr)
    return (m[1].lower(), float(m[2])) if m else None


def exclusive(a, b):
    """True when two condition lists can never both hold."""
    for ea, ta in a:
        for eb, tb in b:
            if ta != tb and ea.replace(" ", "").lower() == eb.replace(" ", "").lower():
                return True
            if ta and tb:
                x, y = equals(ea), equals(eb)
                if x and y and x[0] == y[0] and x[1] != y[1]:
                    return True
    return False


def as_text(paths):
    """Ini expression that is true when any of the condition lists holds."""
    parts = []
    for path in dict.fromkeys(paths):
        atoms = [(e if equals(e) else f"({e})") if t else f"!({e})" for e, t in path]
        parts.append(" && ".join(atoms))
    return parts[0] if len(parts) == 1 else " || ".join(f"({p})" if "&&" in p else p for p in parts)


# ---------------------------------------------------------------- understanding a mod
def big_draws(ini):
    """[(section, vertices)] for sections that send more vertices than the loader allows.
    Some mods ask for more than their model has, so the size of the bone file counts, not just the draw line."""
    text = read_ini(ini)
    if not any(int(n) > LIMIT for n in re.findall(r'(?im)^\s*draw\s*=\s*(\d+)', text)):
        return []
    lines, found, secs = text.split("\n"), [], sections(text)
    res = {low: dict(key_value(strip(lines[n])) for n in nums) for low, _, nums in secs if low.startswith("resource")}
    for low, name, numbers in secs:
        for no in numbers:
            m = re.match(r'draw\s*=\s*(\d+)\s*,\s*\d+\s*$', strip(lines[no]), re.I)
            if m and int(m[1]) > LIMIT:
                info = next((res[v.lower()] for k, v in (key_value(strip(lines[n])) for n in numbers)
                             if k == "vb1" and v.lower() in res), {})
                path = ini.parent / info.get("filename", "?").replace("\\", "/")
                real = path.stat().st_size // 32 if path.is_file() and info.get("stride") == "32" else int(m[1])
                if min(real, int(m[1])) > LIMIT:
                    found.append((name, min(real, int(m[1]))))
                break
    return found


def active_inis(folder):
    for root, dirs, files in os.walk(folder):
        for f in sorted(files):
            if f.lower().endswith(".ini") and not f.lower().startswith("disabled") and f.lower() != "desktop.ini":
                yield Path(root) / f


class Model:
    def __init__(self, ini):
        import numpy as np
        self.np, self.ini, self.dir = np, ini, ini.parent
        self.text = read_ini(ini)
        self.lines = self.text.split("\n")
        self.secs = sections(self.text)
        self.res = {}
        for low, name, numbers in self.secs:
            if low.startswith("resource"):
                self.res[low] = dict(key_value(strip(self.lines[n])) for n in numbers)
        self.find()

    def load(self, name, stride, what):
        info = self.res.get(name.lower())
        if not info or "filename" not in info:
            raise Refuse(f"the {what} data is not a plain file ({name})")
        path = self.dir / info["filename"].replace("\\", "/")
        if not path.is_file():
            raise Refuse(f"missing file: {info['filename']}")
        data = self.np.fromfile(path, dtype=self.np.uint8)
        if stride is None:
            kind = info.get("format", "").upper()
            if "R32_UINT" not in kind and "R16_UINT" not in kind:
                raise Refuse(f"unknown index format in {name}")
            return data.view(self.np.uint32 if "R32" in kind else self.np.uint16).astype(self.np.uint32)
        if int(info.get("stride", 0)) != stride and what != "texture position":
            raise Refuse(f"unexpected {what} layout (stride {info.get('stride')})")
        return data.reshape(-1, int(info["stride"]))

    def find(self):
        np, entries, self.stray = self.np, {}, []
        for low, name, numbers in self.secs:
            if low.startswith("customshader") and any(
                    key_value(strip(self.lines[n]))[0] in ("cs", "dispatch", "gs") for n in numbers):
                raise Refuse("it has its own compute shaders (usually an animated mod)")
            if low.startswith(("textureoverride", "commandlist", "shaderoverride")):
                entries[low] = list(walk(self.lines, numbers, self.stray))
        hits = [(sec, e) for sec, es in entries.items() for e in es
                if key_value(e[1])[0] == "draw" and re.fullmatch(r'\d+\s*,\s*\d+', key_value(e[1])[1])
                and int(key_value(e[1])[1].split(",")[0]) > LIMIT]
        if not hits:
            raise Refuse("it is not over the limit")
        if len(hits) > 1:
            raise Refuse("several models are merged into one ini")
        self.blend_sec, (self.draw_line, draw, self.draw_conds) = hits[0]
        self.count, start = (int(x) for x in key_value(draw)[1].split(","))
        if start or not self.blend_sec.startswith("textureoverride"):
            raise Refuse("the model is sent in a way this script does not know")

        def setters(key, sec=None):
            return [(s, e) for s, es in entries.items() for e in es
                    if key_value(e[1])[0] == key and (sec is None or s == sec)]

        def resource(entry):
            v = re.sub(r'^(ref|reference|copy)\s+', '', key_value(entry[1])[1], flags=re.I)
            return v if v.lower().startswith("resource") else None

        blends = [e for _, e in setters("vb1", self.blend_sec)]
        if len(blends) != 1 or not resource(blends[0]):
            raise Refuse("the bone data is switched by toggles or missing")
        self.blend_name = resource(blends[0])
        self.blend = self.load(self.blend_name, 32, "bone")
        self.asked, self.count = self.count, min(self.count, len(self.blend))
        if self.count <= LIMIT:
            raise Refuse("it is not over the limit")

        def rows(name):
            info = self.res.get((name or "").lower(), {})
            p = self.dir / info.get("filename", "?").replace("\\", "/")
            return p.stat().st_size // int(info["stride"]) if p.is_file() and info.get("stride", "0") != "0" else -1

        pos = {resource(e).lower(): resource(e) for _, e in setters("vb0") if rows(resource(e)) == self.count}
        tex = {resource(e).lower(): resource(e) for s, e in setters("vb1")
               if s != self.blend_sec and rows(resource(e)) == self.count}
        if len(pos) != 1 or len(tex) != 1:
            raise Refuse(f"expected one position and one texture position file, found {len(pos)} and {len(tex)}")
        self.pos_name, self.tex_name = next(iter(pos.values())), next(iter(tex.values()))
        self.pos, self.tex = self.load(self.pos_name, 40, "position"), self.load(self.tex_name, 0, "texture position")
        if not len(self.pos) == len(self.blend) == len(self.tex) == self.count:
            raise Refuse("the model files do not have matching sizes")

        # every place that draws this model
        prefix = re.sub(r'(?i)^resource|blend$', '', self.blend_name).lower()
        self.draws, self.ibs = [], {}
        for sec, es in entries.items():
            ib = [e for e in es if key_value(e[1])[0] == "ib" and resource(e)]
            if not ib or not resource(ib[0]).lower().startswith("resource" + prefix):
                if any(key_value(e[1])[0] == "drawindexed" and key_value(e[1])[1].lower() != "auto" for e in es) and ib:
                    raise Refuse(f"[{sec}] draws something this script does not know")
                continue
            if len(ib) != 1:
                raise Refuse(f"[{sec}] switches between several index files (a merged mod)")
            name = resource(ib[0])
            data = self.load(name, None, "index")
            if len(data) == 0 or int(data.max()) >= self.count:
                continue                                   # belongs to a smaller model in the same ini
            if any(key_value(e[1])[0] in ("vb0", "vb1", "vb2", "drawindexedinstanced") for e in es):
                raise Refuse(f"[{sec}] replaces vertex data itself")
            if any(e[1].startswith("$") for e in es):
                raise Refuse(f"[{sec}] changes toggles while drawing")
            if name.lower() in self.ibs:
                raise Refuse(f"{name} is used by two sections")
            self.ibs[name.lower()] = dict(name=name, data=data, pieces=[], sec=sec)
            di = [e for e in es if key_value(e[1])[0] == "drawindexed"]
            if not di:                                     # drawn by the 'drawindexed = auto' of the IB section
                di = [(None, f"drawindexed = {len(data)}, 0, 0", ib[0][2])]
            for no, s, conds in di:
                v = key_value(s)[1].lower()
                nums = [len(data), 0, 0] if v == "auto" else [int(x) for x in v.split(",")] \
                    if re.fullmatch(r'\d+\s*,\s*\d+\s*,\s*\d+', v) else None
                if not nums or nums[2] or nums[0] % 3 or nums[0] + nums[1] > len(data):
                    raise Refuse(f"[{sec}] has a draw line this script does not know: {s}")
                if nums[0]:
                    self.draws.append(dict(ib=name.lower(), line=no, n=nums[0], first=nums[1],
                                           conds=tuple(c for c in conds if c not in self.draw_conds)))
        if not self.draws:
            raise Refuse("no draw lines found for this model")
        known = set(self.ibs)
        for low, info in self.res.items():
            if low.startswith("resource" + prefix) and low.endswith("ib") and low not in known and \
                    any(low in strip(l).lower() for l in self.lines if "=" in l and not strip(l).startswith("[")):
                p = self.dir / info.get("filename", "?").replace("\\", "/")
                if p.is_file() and int(self.load(low, None, "index").max()) >= LIMIT:
                    raise Refuse(f"{low} is used in a way this script does not know")
        for e, _ in {c for d in self.draws for c in d["conds"]}:
            if not re.fullmatch(r'[\w\s$\\.()=!<>&|+\-*/~\']+', e):
                raise Refuse(f"a condition this script does not know: {e}")

    # ------------------------------------------------------------ planning
    def plan(self):
        """Parts (draws that share vertices) -> rooms (parts that can never be worn together)."""
        np = self.np
        ranges = {}
        for d in self.draws:
            ranges.setdefault((d["ib"], d["first"], d["n"]), []).append(d)
        items = []
        for (ib, first, n), ds in ranges.items():
            idx = self.ibs[ib]["data"][first:first + n]
            items.append(dict(ib=ib, first=first, n=n, draws=ds, idx=idx, verts=np.unique(idx)))
        owner, parent = np.full(self.count, -1, np.int64), list(range(len(items)))

        def root(i):
            while parent[i] != i:
                i = parent[i]
            return i
        for i, it in enumerate(items):
            for j in np.unique(owner[it["verts"]]):
                if j >= 0:
                    parent[root(int(j))] = root(i)
            owner[it["verts"]] = i
        groups = {}
        for i, it in enumerate(items):
            groups.setdefault(root(i), []).append(it)
        self.parts = []
        for g in groups.values():
            verts = np.unique(np.concatenate([it["verts"] for it in g]))
            paths = [d["conds"] for it in g for d in it["draws"]]
            self.parts.append(dict(items=g, verts=verts, paths=paths, always=() in paths))
        self.parts.sort(key=lambda p: -len(p["verts"]))
        self.rooms = []
        for p in self.parts:
            for room in self.rooms:
                if all(exclusive(a, b) for q in room for a in p["paths"] for b in q["paths"]):
                    room.append(p)
                    break
            else:
                self.rooms.append([p])

    def simplify(self, work, max_move):
        np, shapes, seen = self.np, [], {}
        rng = np.random.default_rng(1)
        pf = self.pos.copy().view(np.float32).reshape(self.count, 10)
        weight = self.blend[:, :16].copy().view(np.float32).reshape(-1, 4)
        bone = self.blend[:, 16:].copy().view(np.int32).reshape(-1, 4)
        if bone.min() < 0 or bone.max() > 4096 or not np.isfinite(pf[:, :3]).all():
            raise Refuse("the model data looks damaged or protected")
        noise = rng.uniform(-1, 1, (int(bone.max()) + 1, 3)).astype(np.float32)
        for p in self.parts:
            v = p["verts"]
            local = [np.searchsorted(v, it["idx"]).astype(np.uint32) for it in p["items"]]
            key = (self.pos[v].tobytes(), self.blend[v].tobytes(), *(x.tobytes() for x in local))
            p["same"] = key[:2]
            if hash(key) not in seen:
                i = seen[hash(key)] = len(shapes)
                pf[v, :3].tofile(work / f"{i}.pos")
                skin = (weight[v][:, :, None] * noise[bone[v]]).sum(1)
                uv = self.tex[v][:, -8:].copy().view(np.float32).reshape(-1, 2) if self.tex.shape[1] >= 8 \
                    else np.zeros((len(v), 2), np.float32)
                np.concatenate([pf[v, 3:6], np.nan_to_num(uv), skin], 1).astype(np.float32).tofile(work / f"{i}.att")
                for k, x in enumerate(local):
                    x.tofile(work / f"{i}_{k}.idx")
                shapes.append(dict(i=i, draws=[0] * len(local), keep=p["always"]))
            p["shape"] = seen[hash(key)]
            shapes[p["shape"]]["keep"] |= p["always"]
        job = dict(shapes=shapes, limit=TARGET, maxMove=max_move, regions=[[p["shape"] for p in r] for r in self.rooms])
        (work / "job.json").write_text(json.dumps(job), encoding="utf-8")
        node = shutil.which("node")
        if not node:
            raise Refuse("Node.js is not installed (https://nodejs.org)")
        run = subprocess.run([node, str(HERE / "vertex_fix" / "simplify.mjs"), str(work)],
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
        if run.returncode:
            raise Refuse("the simplifier failed: " + run.stderr.strip()[-300:])
        result = json.loads((work / "result.json").read_text(encoding="utf-8"))
        if not result["fits"]:
            raise Refuse(f"it still needs {result['total']:,} vertices at the allowed {max_move * 1000:g} mm of change")
        if result["worst"] is None:
            raise Refuse(f"some points would move more than {max_move * 1000:g} mm (raise it with --max-mm)")
        for p in self.parts:
            for k, it in enumerate(p["items"]):
                it["new"] = p["verts"][np.fromfile(work / f"{p['shape']}_{k}.new", np.uint32)]
            p["keep"] = np.unique(np.concatenate([it["new"] for it in p["items"]]))
        return result

    # ------------------------------------------------------------ writing
    def build(self, out):
        np = self.np
        stem = re.sub(r'(?i)^resource|blend$', '', self.blend_name) + TAG
        pos, blend, at, seen = [], [], 0, {}
        pages, base = [], 0
        for room in self.rooms:
            room_size = max(len(p["keep"]) for p in room)
            for k, p in enumerate(room):
                v = p["keep"]
                data = (self.pos[v].tobytes(), self.blend[v].tobytes())
                if data not in seen:
                    seen[data] = at
                    pos.append(self.pos[v]); blend.append(self.blend[v]); at += len(v)
                p.update(src=seen[data], base=base, page=k, size=room_size)
                if k == len(pages):
                    pages.append([np.zeros((TARGET + 100, self.tex.shape[1]), np.uint8), 0])
                pages[k][0][base:base + len(v)] = self.tex[v]
                pages[k][1] = max(pages[k][1], base + len(v))
            base += room_size
        self.total = base
        np.concatenate(pos).tofile(out / f"{stem}Position.buf")
        np.concatenate(blend).tofile(out / f"{stem}Blend.buf")
        for k, (data, used) in enumerate(pages):
            data[:used].tofile(out / f"{stem}Texcoord{k}.buf")
        files = {self.pos_name.lower(): f"{stem}Position.buf", self.blend_name.lower(): f"{stem}Blend.buf",
                 self.tex_name.lower(): f"{stem}Texcoord0.buf"}

        edit, self.expected = {}, {}
        chunks, first = {k: [] for k in self.ibs}, {k: 0 for k in self.ibs}
        for p in self.parts:
            for it in p["items"]:
                new = np.searchsorted(p["keep"], it["new"]).astype(np.uint32) + p["base"]
                start = first[it["ib"]]
                chunks[it["ib"]].append(new); first[it["ib"]] += len(new)
                for d in it["draws"]:
                    self.expected[d["line"], d["ib"]] = it["new"]
                    if d["line"] is None:
                        if p["page"]:
                            raise Refuse("an automatic draw would need its own texture positions")
                        continue
                    ind = re.match(r'\s*', self.lines[d["line"]])[0]
                    lines = [f"{ind}drawindexed = {len(new)}, {start}, 0"]
                    if p["page"]:
                        lines = [f"{ind}vb1 = {self.tex_name}{TAG}{p['page']}", *lines, f"{ind}vb1 = {self.tex_name}"]
                    edit[d["line"]] = lines
        for k, ib in self.ibs.items():
            files[k] = f"{stem}{re.sub(r'(?i)^resource', '', ib['name'])}.ib"
            np.concatenate(chunks[k]).astype(np.uint32).tofile(out / files[k])

        ind = re.match(r'\s*', self.lines[self.draw_line])[0]
        code = [f"{ind}; fix_vertex_limit.py: only the parts being worn are sent, each in its own fixed place"]
        for room in self.rooms:
            size = room[0]["size"]
            if len(room) == 1 and room[0]["always"]:
                code.append(f"{ind}draw = {size}, {room[0]['src']}")
                continue
            for k, p in enumerate(room):
                code.append(f"{ind}{'else if' if k else 'if'} {as_text(p['paths'])}")
                code.append(f"{ind}    draw = {len(p['keep'])}, {p['src']}")
                if len(p["keep"]) < size:
                    code.append(f"{ind}    draw = {size - len(p['keep'])}, 0")
            code += [f"{ind}else", f"{ind}    draw = {size}, 0", f"{ind}endif"]
        edit[self.draw_line] = code
        for n in self.stray:
            edit[n] = ["; endif   ; extra endif, removed by fix_vertex_limit.py"]
        for low, name, numbers in self.secs:
            for n in numbers:
                k, v = key_value(strip(self.lines[n]))
                if low in files and k == "filename":
                    edit[n] = [f"filename = {files[low]}"]
                elif low in self.ibs and k == "format":
                    edit[n] = ["format = DXGI_FORMAT_R32_UINT"]
                elif k == "override_vertex_count" and v == str(self.asked):
                    edit[n] = [re.match(r'\s*', self.lines[n])[0] + f"override_vertex_count = {self.total}"]
        text = []
        for n, line in enumerate(self.lines):
            text += edit.get(n, [line])
        for k in range(1, len(pages)):
            text += ["", f"[{self.tex_name}{TAG}{k}]", "type = Buffer", f"stride = {self.tex.shape[1]}",
                     f"filename = {stem}Texcoord{k}.buf"]
        with open(out / self.ini.name, "w", encoding="utf-8", errors="surrogateescape", newline="\n") as f:
            f.write("\n".join(text) + "\n")

    # ------------------------------------------------------------ testing
    def test(self, out, rounds=400):
        """Run the new ini the way the loader would and compare every triangle with the original model."""
        np = self.np

        def rowhash(a):
            a = np.ascontiguousarray(a)
            a = np.pad(a, ((0, 0), (0, -a.shape[1] % 4))).view(np.uint32).astype(np.uint64)
            h = np.zeros(len(a), np.uint64)
            for i in range(a.shape[1]):
                h = (h ^ a[:, i]) * np.uint64(1099511628211) + np.uint64(i + 1)
                h ^= h >> np.uint64(29)
            return h

        def tri(v, t):
            h = (v * np.uint64(7) + t).reshape(-1, 3)
            return h[:, 0] * np.uint64(5) + h[:, 1] * np.uint64(11) + h[:, 2] * np.uint64(17)

        skin0, tex0 = rowhash(self.pos) * np.uint64(3) + rowhash(self.blend), rowhash(self.tex)
        want = {k: np.sort(tri(skin0[v], tex0[v])) for k, v in self.expected.items()}

        lines = read_ini(out / self.ini.name).split("\n")
        secs = {low: nums for low, _, nums in sections("\n".join(lines))}
        res = {low: dict(key_value(strip(lines[n])) for n in nums) for low, nums in secs.items() if low.startswith("resource")}

        def data(name, stride=True):
            info = res[name.lower()]
            p = out / info["filename"]
            return np.fromfile(p, np.uint8).reshape(-1, int(info["stride"])) if stride else np.fromfile(p, np.uint32)
        skin1 = rowhash(data(self.pos_name)) * np.uint64(3) + rowhash(data(self.blend_name))
        tex1 = {n: rowhash(data(n)) for n in res if n.startswith(self.tex_name.lower()) and "filename" in res[n]
                and TAG in res[n]["filename"]}

        var = re.compile(r'\$[A-Za-z_\\][\w\\]*')
        values = {}
        everything = {e for d in self.draws for e, _ in d["conds"]} | {e for e, _ in self.draw_conds}
        for e in everything:
            for v in var.findall(e):
                values.setdefault(v.lower(), {0.0})
            for v, n in re.findall(r'(\$[A-Za-z_\\][\w\\]*)\s*(?:==|!=|<=|>=|<|>)\s*(-?\d+(?:\.\d+)?)', e):
                values[v.lower()] |= {float(n), float(n) + 1}
        fixed = {}
        for e, truth in self.draw_conds:
            x = equals(e)
            if x and truth:
                fixed[x[0]] = x[1]

        def truth(expr, state):
            s = var.sub(lambda m: repr(state.get(m[0].lower(), 0.0)), expr)
            s = re.sub(r'!(?!=)', ' not ', s.replace("&&", " and ").replace("||", " or "))
            if not re.fullmatch(r'(?:[\d\s.()=!<>+\-*/e]|and|or|not)+', s):
                raise Refuse(f"cannot test the condition: {expr}")
            return bool(eval(s, {"__builtins__": {}}))

        def frame(state):
            sent = []
            for _, s, conds in walk(lines, secs[self.blend_sec]):
                k, v = key_value(s)
                if k == "draw" and all(truth(e, state) == t for e, t in conds):
                    n, start = (int(x) for x in v.split(","))
                    if n <= 0 or start + n > len(skin1):
                        raise Refuse("test failed: a draw runs past the end of the model")
                    sent.append(skin1[start:start + n])
            sent = np.concatenate(sent)
            if len(sent) > LIMIT:
                raise Refuse("test failed: still over the limit")
            got = []
            for ib in self.ibs.values():
                index, vb, drew = None, self.tex_name.lower(), False
                for _, s, conds in walk(lines, secs[ib["sec"]]):
                    k, v = key_value(s)
                    if k not in ("ib", "vb1", "drawindexed") or not all(truth(e, state) == t for e, t in conds):
                        continue
                    if k == "ib":
                        index = indexes[v.lower()]
                    elif k == "vb1":
                        vb = v.lower()
                    else:
                        n, start, _b = (int(x) for x in v.split(","))
                        ix = index[start:start + n]
                        if len(ix) != n or ix.max() >= len(sent) or ix.max() >= len(tex1[vb]):
                            raise Refuse("test failed: a piece points outside the model")
                        got.append(tri(sent[ix], tex1[vb][ix]))
                if index is not None and any(d["line"] is None and d["ib"] == ib["name"].lower() for d in self.draws):
                    got.append(tri(sent[index], tex1[vb][index]))
            return np.sort(np.concatenate(got)) if got else np.zeros(0, np.uint64), len(sent)

        indexes = {k: data(k, False) for k in self.ibs}
        zero = {**{v: 0.0 for v in values}, **fixed}
        free = [v for v in values if v not in fixed]
        states = [zero] + [{**zero, v: x} for v in free for x in sorted(values[v])]
        rng = random.Random(1)
        states += [{**zero, **{v: rng.choice(sorted(values[v])) for v in free}} for _ in range(rounds if free else 0)]
        for state in states:
            got, size = frame(state)
            shown = [want[d["line"], d["ib"]] for d in self.draws if all(truth(e, state) == t for e, t in d["conds"])]
            shown = np.sort(np.concatenate(shown)) if shown else np.zeros(0, np.uint64)
            if len(got) != len(shown) or not (got == shown).all():
                raise Refuse("test failed: the result does not match the original for "
                             + ", ".join(f"{k}={v:g}" for k, v in state.items() if v))
        return len(states)


# ---------------------------------------------------------------- commands
def mb(paths):
    return sum(p.stat().st_size for p in paths) / 1e6


def files_used(ini):
    """Files named by an ini, as full paths."""
    out = set()
    for line in read_ini(ini).split("\n"):
        k, v = key_value(strip(line))
        if k == "filename" and v:
            out.add((ini.parent / v.replace("\\", "/")).resolve())
    return out


def made_files(folder):
    return [p for p in folder.iterdir() if p.is_file() and TAG in p.name and p.suffix in (".buf", ".ib")]


def check(folder):
    found = total = 0
    for ini in active_inis(folder):
        total += 1
        for sec, n in big_draws(ini):
            found += 1
            print(f"⚠️ {n:,} vertices (limit {LIMIT:,}): {ini.relative_to(folder)}")
            try:
                Model(ini)
                print("   ✅ looks fixable: run this script on its folder")
            except Refuse as e:
                print(f"   ❌ cannot be fixed by this script: {e}")
            break
    print(f"\n{total} ini file(s) checked, {found} over the limit")
    return 0


def fix(folder, max_mm):
    todo = [ini for ini in active_inis(folder) if big_draws(ini)]
    if not todo:
        print(f"✅ Nothing to do: no mod here sends more than {LIMIT:,} vertices.")
        return 0
    if len(todo) > 1:
        print(f"❌ {len(todo)} mods here are over the limit. Run this on one mod folder at a time:")
        for ini in todo:
            print("  ", ini.parent.relative_to(folder))
        return 1
    ini = todo[0]
    backup = ini.with_name(ini.name + BACKUP)
    if backup.exists():
        raise Refuse(f"{backup.name} already exists. Run 'restore' first")
    print(f"🔧 {ini.parent.name}")
    model = Model(ini)
    print(f"   {model.count:,} vertices, limit {LIMIT:,}. Working, this can take a minute...")
    with tempfile.TemporaryDirectory(prefix="vfix_") as tmp:
        work, out = Path(tmp) / "work", Path(tmp) / "out"
        work.mkdir(); out.mkdir()
        model.plan()
        result = model.simplify(work, max_mm / 1000)
        model.build(out)
        tested = model.test(out)
        new = [p for p in out.iterdir() if p.name != ini.name]
        clash = [p.name for p in new if (ini.parent / p.name).exists()]
        if clash:
            raise Refuse(f"{clash[0]} already exists in the mod folder")
        old = [p for p in files_used(ini) - files_used(out / ini.name) if p.is_file() and p.suffix.lower() in (".buf", ".ib")]
        size_new, size_old = mb(new), mb(old)
        done = []
        try:
            for p in new:
                done.append(ini.parent / p.name)
                shutil.copyfile(p, done[-1])
            shutil.copy2(ini, backup)
            shutil.copyfile(out / ini.name, str(ini) + ".tmp")
            os.replace(str(ini) + ".tmp", ini)
        except OSError:
            for p in done + [backup, Path(str(ini) + ".tmp")]:
                p.unlink(missing_ok=True)
            raise
    print(f"✅ Fixed: {model.count:,} -> {model.total:,} vertices, {tested} toggle combinations tested")
    print("   Detail: " + ("nothing was simplified" if result["used"] == "none" else
          f"no point moved more than {result['worst'] * 1000:.2f} mm"
          + (" (body included)" if result["used"] == "all" else " (always-visible parts untouched)")))
    print(f"   Space: {size_new:.0f} MB added. The {size_old:.0f} MB of original model files are kept as a backup;")
    print("   if it looks right in game, 'clean' deletes them.")
    print("Press F10 in game to load it.")
    return 0


def find_backup(folder):
    found = [p for p in folder.rglob("*" + BACKUP)]
    if len(found) != 1:
        raise Refuse("no fixed mod in this folder" if not found else "several fixed mods here, pick one mod folder")
    return found[0]


def restore(folder):
    backup = find_backup(folder)
    missing = [p.name for p in files_used(backup) if not p.is_file() and p.suffix.lower() in (".buf", ".ib")]
    if missing:
        raise Refuse(f"the original model files were deleted ({missing[0]})")
    os.replace(backup, backup.with_name(backup.name[:-len(BACKUP)]))
    made = made_files(backup.parent)
    for p in made:
        p.unlink()
    print(f"✅ Original ini is back, {len(made)} file(s) made by this script removed. Press F10 in game.")
    return 0


def clean(folder, yes):
    backup = find_backup(folder)
    ini = backup.with_name(backup.name[:-len(BACKUP)])
    used = set()
    for other in active_inis(folder):                      # never touch a file any live ini still needs
        used |= files_used(other)
    old = sorted(p for p in files_used(backup) - used if p.is_file() and p.suffix.lower() in (".buf", ".ib")
                 and folder.resolve() in p.parents)
    print(f"This deletes {len(old)} original model file(s), {mb(old):.0f} MB, from {ini.parent.name}.")
    print("The fixed mod keeps working, but 'restore' will not be possible any more.")
    if not yes and input("Type y to delete: ").strip().lower() != "y":
        print("Nothing was deleted.")
        return 0
    for p in old:
        p.unlink()
    backup.unlink()
    print(f"✅ Done, {len(old)} file(s) deleted.")
    return 0


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args, max_mm, yes = sys.argv[1:], 1.0, False
    if "--max-mm" in args:
        i = args.index("--max-mm")
        try:
            max_mm = float(args[i + 1])
        except (IndexError, ValueError):
            max_mm = -1
        del args[i:i + 2]
    if "--yes" in args:
        args.remove("--yes"); yes = True
    mode = args[1].lower() if len(args) > 1 else "fix"
    if not args or len(args) > 2 or mode not in ("check", "fix", "restore", "clean") or not 0 < max_mm <= 10:
        print(__doc__)
        return 1
    folder = Path(args[0]).resolve()
    if not folder.is_dir():
        print(f"❌ Folder not found: {folder}")
        return 1
    try:
        return {"check": lambda: check(folder), "fix": lambda: fix(folder, max_mm),
                "restore": lambda: restore(folder), "clean": lambda: clean(folder, yes)}[mode]()
    except Refuse as e:
        print(f"❌ Not changed: {e}")
        return 1
    except ImportError:
        print("❌ numpy is missing. Install it with:  python -m pip install numpy")
        return 1


if __name__ == "__main__":
    sys.exit(main())
