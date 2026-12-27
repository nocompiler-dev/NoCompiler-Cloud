"""Save only requested outputs under new paths, without executing archive contents."""

import io
import zipfile
from pathlib import PurePosixPath


def save(data, outputs):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = archive.infolist()
        if len(members) > 1024 or sum(x.file_size for x in members) > 36 * 1024**2:
            raise ValueError("Artifacts too large")
        for item in members:
            path = PurePosixPath(item.filename)
            if (
                path.is_absolute()
                or ".." in path.parts
                or "\\" in item.filename
                or ":" in item.filename
                or path.as_posix() != item.filename
            ):
                raise ValueError("Invalid archive member")
        for name, dest in outputs.items():
            if name == "proof" and dest.suffix == ".zip":
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as stream:
                    stream.write(data)
                continue
            prefix = {"proof": "", "Generated": "Generated"}.get(
                name, "outputs/" + name
            )
            if not prefix or any(x.filename.startswith(prefix + "/") for x in members):
                dest.mkdir(parents=True, exist_ok=False)
            for item in members:
                if item.filename == prefix:
                    target = dest
                elif not prefix or item.filename.startswith(prefix + "/"):
                    target = dest / item.filename[len(prefix) :].lstrip("/")
                elif (
                    name == "export.lean"
                    and item.filename == "outputs/export.lean.certs.lean"
                ):
                    target = dest.with_name(dest.name + ".certs.lean")
                else:
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(archive.read(item))
