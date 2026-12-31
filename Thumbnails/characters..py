import requests
import json
from pathlib import Path
import time

# Your character images dictionary
character_images = {
  "mizuki" :  "https://tiermaker.com/images//media/template_images/2024/17319747/genshin-impact-characters-48-17319747/zzzzz-1748563657yumemizuki-mizuki.png",
  "nefer" : "https://tiermaker.com/images/chart/chart/genshin-impact-characters-13-792389/zzzzz-1757415655nefer.png",
  "dahlia" :  "https://tiermaker.com/images//media/template_images/2024/17319747/genshin-impact-characters-48-17319747/zzzzz-1752426675dahlia.png",
  "aino" : "https://tiermaker.com/images//media/template_images/2024/17319747/genshin-impact-characters-48-17319747/zzzzz-1754003493aino.png",                      
  "aether" : "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/001-aetherpng.png",
  "lumine": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/002-luminepng.png",
  "amber": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/003-amberpng.png",
  "kaeya": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/004-kaeyapng.png",
  "lisa": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/005-lisapng.png",
  "barbara": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/006-barbarapng.png",
  "razor": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/007-razorpng.png",
  "xiangling": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/008-xianglingpng.png",
  "beidou": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/009-beidoupng.png",
  "xingqiu": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/010-xingqiupng.png",
  "ningguang": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/011-ningguangpng.png",
  "fischl": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/012-fischlpng.png",
  "bennett": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/013-bennettpng.png",
  "noelle": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/014-noellepng.png",
  "chongyun": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/015-chongyunpng.png",
  "sucrose": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/016-succrosepng.png",
  "jean": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/017-jeanpng.png",
  "diluc": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/018-dilucpng.png",
  "qiqi": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/019-qiqipng.png",
  "mona": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/020-monapng.png",
  "keqing": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/021-keqingpng.png",
  "venti": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/022-ventipng.png",
  "klee": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/023-kleepng.png",
  "diona": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/024-dionapng.png",
  "tartaglia": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/025-tartagliapng.png",
  "xinyan": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/026-xinyanpng.png",
  "zhongli": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/027-zhonglipng.png",
  "albedo": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/028-albedopng.png",
  "ganyu": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/029-ganyupng.png",
  "xiao": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/030-xiaopng.png",
  "hutao": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/031-hu-taopng.png",
  "rosaria": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/032-rosariapng.png",
  "yanfei": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/033-yanfeipng.png",
  "eula": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/034-eulapng.png",
  "kazuha": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/035-kazuhapng.png",
  "ayaka": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/036-ayakapng.png",
  "sayu": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/037-sayupng.png",
  "yoimiya": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/038-yoimiyapng.png",
  "aloy": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/039-aloypng.png",
  "kujosara": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/040-kujou-sarapng.png",
  "raiden": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/041-raidenpng.png",
  "kokomi": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/042-kokomipng.png",
  "thoma": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/043-thomapng.png",
  "gorou": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/044-goroupng.png",
  "arataki itto": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/045-arataki-ittopng.png",
  "yunjin": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/046-yun-jinpng.png",
  "shenhe": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/047-shenhepng.png",
  "yaemiko": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/048-yae-mikopng.png",
  "ayato": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/049-ayatopng.png",
  "yelan": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/050-yelanpng.png",
  "kuki shinobu": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/051-kuki-shinobupng.png",
  "heizou": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/052-heizoupng.png",
  "collei": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/053-colleipng.png",
  "tighnari": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/054-tighnaripng.png",
  "dori": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/055-doripng.png",
  "candace": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/056-candacepng.png",
  "cyno": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/057-cynopng.png",
  "nilou": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/058-niloupng.png",
  "nahida": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/059-nahidapng.png",
  "layla": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/060-laylapng.png",
  "faruzan": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/061-faruzanpng.png",
  "wanderer": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/062-wandererpng.png",
  "yaoyao": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/063-yaoyaopng.png",
  "alhaitham": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/064-alhaithampng.png",
  "dehya": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/065-dehyapng.png",
  "mika": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/066-mikapng.png",
  "kaveh": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/067-kavehpng.png",
  "baizhu": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/068-baizhupng.png",
  "kirara": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1681942159069-kirara.png",
  "lyney": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1688731985070-lyney.png",
  "lynette": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1688731985071-lynette.png",
  "freminet": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1688731985072-freminet.png",
  "neuvillette": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1692493968073-neuvillette.png",
  "wriothesley": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1692493968074-wriothsley.png",
  "furina": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1695830656075-furina.png",
  "charlotte": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1695830656076-charlotte.png",
  "navia": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1699557887077-navia.png",
  "chevreuse": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1699557887078-chevreuse.png",
  "xianyun": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1703104051079-xianyun.png",
  "gaming": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1703104051080-gaming.png",
  "chiori": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1708351208081-chiori.png",
  "arlecchino": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1711246594082---arlecchino.png",
  "clorinde": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1717524966083---chlorinde.png",
  "sigewinne": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1717524966084---sigewinne.png",
  "sethos": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1717524966085---sethos.png",
  "emilie": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1722102872086---emelie.png",
  "kachina": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1726254406087---kachina.png",
  "mualani": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1726254406088---mualani.png",
  "kinich": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1726254406089---kinich.png",
  "xilonen": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-1726254406090---xilonen.png",
  "chasca": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-173150777491-chasca.png",
  "ororon": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-173150777492-ororon.png",
  "mavuika": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-173298606593-mavuika.png",
  "citlali": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-173298606594-citlali.png",
  "lanyan": "https://tiermaker.com/images/template_images/2022/15639832/genshin-impact-characters-version-36-tier-list-maker-15639832/zzzzz-173298606595-lanyan.png",
}

def download_character_images(character_dict, output_folder=Path(__file__).resolve().parent / "genshin_characters"):
    """Download all character images to a folder"""
    
    output_path = Path(output_folder)
    output_path.mkdir(exist_ok=True)
    
    print(f"Downloading {len(character_dict)} character images to '{output_folder}/'")
    
    success_count = 0
    failed = []
    
    for char_name, url in character_dict.items():
        if (output_path / f"{char_name}.png").exists():
            success_count += 1
            continue
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            
            # Save to file
            file_path = output_path / f"{char_name}.png"
            with open(file_path, 'wb') as f:
                f.write(response.content)
            
            print(f"✓ Downloaded: {char_name}")
            success_count += 1
            
            # Be polite to the server
            time.sleep(0.5)
            
        except Exception as e:
            print(f"✗ Failed: {char_name} - {e}")
            failed.append(char_name)
    
    print(f"\n{'='*50}")
    print(f"Download complete!")
    print(f"Success: {success_count}/{len(character_dict)}")
    
    if failed:
        print(f"Failed: {len(failed)}")
        print(f"Failed characters: {', '.join(failed)}")

# Run the download
if __name__ == "__main__":
    download_character_images(character_images)