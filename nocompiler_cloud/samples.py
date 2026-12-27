"""Offline examples bundled with the client."""

import json
import shlex
from importlib.resources import files
from pathlib import Path


def catalog():
    root = files(__package__).joinpath("examples")
    return {
        folder.name: folder
        for folder in sorted(root.iterdir(), key=lambda item: item.name)
        if folder.joinpath("example.json").is_file()
    }


def metadata(folder):
    return json.loads(folder.joinpath("example.json").read_text(encoding="utf-8"))


def list_examples(examples):
    for name, folder in examples.items():
        print(f"{name}  {metadata(folder)['description']}")


def generate(folder, output):
    name = folder.name
    info = metadata(folder)
    dest = output or Path(name)
    dest.mkdir(parents=True, exist_ok=False)
    for filename in ("original.s", "candidate.s"):
        (dest / filename).write_bytes(folder.joinpath(filename).read_bytes())

    def command(directory):
        return shlex.join(
            [
                "nocompiler-cloud",
                "equiv",
                "prove",
                str(directory / "original.s"),
                str(directory / "candidate.s"),
                "--target",
                info["target"],
                "--keep",
                str(directory / "proof.zip"),
            ]
        )

    (dest / "README.md").write_text(
        f"# {name}\n\n{info['description']}\n\n"
        "With the API URL and token configured, run this from the example directory.\n\n"
        f"```bash\n{command(Path('.'))}\n```\n",
        encoding="utf-8",
    )
    print(f"Created {dest}\n\n{command(dest)}")
