from pathlib import Path

def hex_bytes(data: bytes) -> str:
    return data.hex()

def debug_log(enabled: bool, message: str) -> None:
    if enabled:
        print(message)

def print_file_bytes(files: list):
    for filename in files:
        paths = list(Path("test/input").glob(filename))
        paths += list(Path("test/output").glob(filename))
        paths += list(Path("test/img").glob(filename))
        for path in paths:
            with open(path, 'rb') as f:
                data = f.read()
                print(f"File: {path}")
                for byte in data:
                    print(f"{byte:02X}", end=' ')
                print("\n")

def is_equal_bytes(files: list):
    if len(files) != 2:
        raise ValueError("Exactly two files must be provided for comparison.")
    else:
        paths = []
        for filename in files:
            paths.extend(list(Path("test/input").glob(filename)))
            paths.extend(list(Path("test/output").glob(filename)))
            paths.extend(list(Path("test/img").glob(filename)))
        print(f"Comparing files: {paths}")
        (file1, file2) = paths # type: ignore
        with open(file1, 'rb') as f1, open(file2, 'rb') as f2:
            data1 = f1.read()
            data2 = f2.read()
            return data1 == data2
    