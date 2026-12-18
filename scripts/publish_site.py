"""Publish the RS VINA website and verify the public release on Windows."""

import argparse
import concurrent.futures
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = "https://rsvina.com"
REPO = "https://github.com/itsnayuta/rsvina-web.git"
COMPOSE = ["docker", "compose", "--project-name", "rsvina", "--profile", "production"]
ASSET_TYPES = {".css", ".js", ".webp", ".svg", ".png", ".jpg", ".jpeg", ".avif", ".woff2", ".ico", ".mp4"}


def run(*args, cwd=ROOT, capture=False, **env):
    result = subprocess.run(args, cwd=cwd, check=True, env={**os.environ, **env},
                            stdout=subprocess.PIPE if capture else None)
    return result.stdout


def git(*args):
    return run("git", *args, capture=True).decode("utf-8").strip("\r\n")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def changes():
    status = git("status", "--porcelain=v1", "-z", "--no-renames", "-uall", "--", "site")
    for line in status.split("\0"):
        if not line:
            continue
        path = Path(line[3:])
        page = path.parent == Path("site") and path.suffix == ".html"
        asset = path.is_relative_to("site/assets") and path.suffix.lower() in ASSET_TYPES
        require((page or asset) and not (ROOT / path).is_symlink(),
                f"Tệp cần kiểm tra riêng trước khi đăng: {path}")
        require(line[0] == " " or line.startswith("??") or line[1] == " ",
                f"Tệp đang được chọn một phần trong Git: {path}. Hãy kiểm tra lại trước khi đăng.")
    return status


def remote():
    return git("ls-remote", "--exit-code", "origin", "refs/heads/main").split()[0]


def fetch(url):
    return run("curl.exe", "-4", "-fsS", "--max-time", "15", "--retry", "2", url, capture=True)


def verify(release):
    checks = {}
    for file in release.rglob("*.html"):
        route = "/" + file.relative_to(release).as_posix().removesuffix("index.html")
        marker = re.search(rb'<meta name="rs-version" content="[a-f0-9]{12}">', file.read_bytes())
        require(marker, f"Thiếu mã phiên bản tại {route}")
        checks[route] = marker[0]
    page_count = len(checks)
    for file in (release / "assets").rglob("*"):
        if not file.is_file() or file.suffix.lower() not in ASSET_TYPES:
            continue
        data = file.read_bytes()
        key = hashlib.sha256(data).hexdigest()[:12]
        checks[f"/{quote(file.relative_to(release).as_posix())}?v={key}"] = data

    def check(route):
        data = fetch(PUBLIC + route)
        valid = data == checks[route] if route.startswith("/assets/") else checks[route] in data
        require(valid, f"Website chưa trả đúng bản mới tại {route}")

    require(checks and "/" in checks, "Bản dựng thiếu trang chủ.")
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(check, checks))
    print(f"Đã đối chiếu {page_count} trang và {len(checks) - page_count} tệp giao diện trên {PUBLIC}.")
    images = release / "assets/images"
    for name in ("hero-download-green", "hero-download-light", "hero-leaf-base"):
        file = images / f"{name}.svg"
        path = ET.parse(file).find(".//{*}path")
        print(f"  {file.name}  {path.get('fill')}  (opacity {path.get('opacity', '1')})")


def publish(check_only=False, *, assume_yes=False):
    print("RS VINA  |  Cập nhật rsvina.com và GitHub")
    require(git("branch", "--show-current") == "main", "Hãy chuyển về nhánh main.")
    require(git("remote", "get-url", "--push", "origin") == REPO, "Sai kho GitHub của RS VINA.")
    for state in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-apply", "rebase-merge", "sequencer"):
        require(not (ROOT / git("rev-parse", "--git-path", state)).exists(), "Git đang xử lý thay đổi khác.")
    before = git("rev-parse", "HEAD")
    upstream = remote()
    require(git("merge-base", before, upstream) == upstream, "GitHub có bản mới hơn. Hãy đồng bộ trước.")
    if before != upstream:
        print("Commit đang chờ đẩy lên GitHub:")
        print(git("log", "--oneline", upstream + "..HEAD"))
    pending = changes()
    print("Các thay đổi trong site/ (M sửa, ?? thêm, D xóa):")
    print(pending.replace("\0", "\n") if pending else "Không có thay đổi. Sẽ đăng lại bản đã lưu.")
    print("Màu banner lấy từ hero-download-green.svg và hero-download-light.svg.")
    if "hero-leaf-base.svg" in pending:
        print("Lưu ý: hero-leaf-base.svg chỉ quyết định đường cong. Đổi màu ở hero-download-green.svg.")
    if not check_only and not assume_yes and input("Nhập Y rồi Enter để đăng, hoặc Enter để hủy: ").strip().upper() != "Y":
        print("Đã hủy. Chưa đăng gì.")
        return
    print("[1/5] Kiểm tra mã nguồn và Docker Desktop...", flush=True)
    run(sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests")
    if subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        run("docker", "desktop", "start", "--timeout", "120")
    require(before == git("rev-parse", "HEAD") and pending == changes(), "Dữ liệu vừa thay đổi. Hãy chạy lại.")
    if check_only:
        print("Kiểm tra đạt. Chưa tạo commit hay đăng lên mạng.")
        return
    print("[2/5] Lưu phiên bản...", flush=True)
    if pending:
        run("git", "add", "-A", "--", "site")
        run("git", "commit", "--only", "-m", datetime.now().strftime("Update RS VINA %Y-%m-%d %H:%M"),
            "--", "site", RSVINA_PUBLISH_DRIVER="1")
    revision = git("rev-parse", "HEAD")
    print("[3/5] Dựng website từ phiên bản", revision[:8], flush=True)
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        archive, source, release = work / "source.zip", work / "src", work / "release"
        run("git", "archive", "--format=zip", "-o", archive, revision)
        with zipfile.ZipFile(archive) as files:
            files.extractall(source)
        if (ROOT / "site/.indexnow").is_file():
            shutil.copyfile(ROOT / "site/.indexnow", source / "site/.indexnow")
        run(sys.executable, "-B", "scripts/build_site.py", "--origin", PUBLIC, "--output", release, cwd=source)
        run(*COMPOSE, "build", "website", cwd=source, RSVINA_PORT="18081")
        require(git("rev-parse", "HEAD") == revision and not changes(), "Có thay đổi mới. Hãy chạy lại.")
        print("[4/5] Đẩy GitHub và cập nhật website...", flush=True)
        run("git", "push", "origin", revision + ":refs/heads/main")
        require(remote() == revision, "GitHub chưa nhận đúng phiên bản.")
        run(*COMPOSE, "up", "-d", "--no-build", "--no-deps", "--wait", "--wait-timeout", "90",
            "website", RSVINA_PORT="18081")
        print("[5/5] Kiểm tra trực tiếp rsvina.com...", flush=True)
        verify(release)
        require(git("rev-parse", "HEAD") == revision and not changes(),
                "Có tệp mới thay đổi trong khi đăng. Hãy chạy lại để đăng các thay đổi đó.")
    print(f"THÀNH CÔNG — {PUBLIC}/ và GitHub đã nhận bản {revision[:8]}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Kiểm tra mà không đăng.")
    mode.add_argument("--yes", action="store_true", help="Đăng không hỏi lại, vẫn kiểm thử và đối chiếu bản công khai.")
    args = parser.parse_args()
    try:
        publish(args.check, assume_yes=args.yes)
    except (OSError, RuntimeError, subprocess.CalledProcessError, EOFError, KeyboardInterrupt) as exc:
        print(f"CHƯA XÁC NHẬN THÀNH CÔNG — {exc}", file=sys.stderr)
        print("Kiểm tra thông báo phía trên rồi chạy lại UP-RSVINA.cmd.", file=sys.stderr)
        sys.exit(1)
