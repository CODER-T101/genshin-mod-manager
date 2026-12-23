import tokenize
from io import BytesIO

def remove_comments(input_file, output_file):
    with open(input_file, "rb") as f:
        tokens = tokenize.tokenize(f.readline)

    cleaned_tokens = []

    for token in tokens:
        if token.type != tokenize.COMMENT:
            cleaned_tokens.append(token)

    result = tokenize.untokenize(cleaned_tokens)

    with open(output_file, "wb") as f:
        f.write(result)


if __name__ == "__main__":
    input_py = "input.py"     # file with comments
    output_py = "output.py"   # cleaned file

    remove_comments(input_py, output_py)
    print("✅ Comments removed successfully.")
