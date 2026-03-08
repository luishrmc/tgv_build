from pathlib import Path

from hp50g.latex2txt import convert_tex_to_hp_text
from hp50g.genT49 import T49Generator

from utils.utils import is_equal_bytes, print_file_bytes

def main() -> None:
    convert_tex_to_hp_text('test/input/hp.tex', 'test/output/hp.txt')
    gen = T49Generator()
    gen.generate_from_file('test/output/hp.txt', 'test/output/hp.T49')


if __name__ == "__main__":
    main()