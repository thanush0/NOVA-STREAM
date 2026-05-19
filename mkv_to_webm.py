import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def find_ffmpeg() -> str:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FileNotFoundError("ffmpeg not found in PATH")
    return ffmpeg


def convert_file(input_path: Path, output_path: Path, ffmpeg: str) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    command = [
        ffmpeg,
        "-y",
        "-i",
        str(input_path),
        "-c:v",
        "libvpx-vp9",
        "-crf",
        "32",
        "-b:v",
        "0",
        "-c:a",
        "libopus",
        str(output_path),
    ]

    print(f"Converting: {input_path} -> {output_path}")
    subprocess.run(command, check=True)


def convert_path(source: Path, output_dir: Path | None, ffmpeg: str) -> None:
    if source.is_file():
        if source.suffix.lower() != ".mkv":
            raise ValueError(f"Not an MKV file: {source}")

        target_dir = output_dir if output_dir else source.parent
        output_path = target_dir / f"{source.stem}.webm"
        convert_file(source, output_path, ffmpeg)
        return

    if source.is_dir():
        mkv_files = sorted(source.rglob("*.mkv"))
        if not mkv_files:
            print("No MKV files found.")
            return

        for mkv_file in mkv_files:
            if output_dir:
                relative = mkv_file.relative_to(source)
                output_path = output_dir / relative.with_suffix(".webm")
            else:
                output_path = mkv_file.with_suffix(".webm")
            convert_file(mkv_file, output_path, ffmpeg)
        return

    raise FileNotFoundError(f"Path not found: {source}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert MKV to WebM using ffmpeg.")
    parser.add_argument("source", help="MKV file or folder containing MKV files")
    parser.add_argument(
        "-o",
        "--output-dir",
        help="Optional output directory. Defaults to the source file/folder location.",
    )
    args = parser.parse_args()

    try:
        ffmpeg = find_ffmpeg()
        source = Path(args.source).resolve()
        output_dir = Path(args.output_dir).resolve() if args.output_dir else None
        convert_path(source, output_dir, ffmpeg)
        print("Done.")
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
