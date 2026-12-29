"""Met a jour l'inventaire reel (fichiers, lignes) de PROJECT_STATUS.md entre les deux marqueurs.

    python scripts/update_status.py
"""
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = {".py", ".sql", ".sh", ".ps1", ".yml", ".yaml", ".json", ".css", ".md", ".Dockerfile", ".toml", ".ini"}
SKIP = {".git", ".github", "runtime", ".venv", "__pycache__", "raw", ".pytest_cache", ".ruff_cache", "node_modules"}
A, B = "<!-- inventaire:debut -->", "<!-- inventaire:fin -->"


def main() -> None:
    rows, total_f, total_l = [], 0, 0
    for d in sorted(p for p in ROOT.iterdir() if p.is_dir() and p.name not in SKIP):
        files = [f for f in d.rglob("*") if f.is_file() and not SKIP & set(f.relative_to(ROOT).parts) and f.name not in (".gitkeep", "__init__.py") and f.stat().st_size]
        lines = sum(len(f.read_text(encoding="utf-8", errors="ignore").splitlines()) for f in files if f.suffix in CODE)
        names = ", ".join(f.name for f in files[:5]) + (", ..." if len(files) > 5 else "")
        rows.append(f"| {d.name}/ | {len(files)} | {lines} | {names or '(vide pour le moment)'} |")
        total_f, total_l = total_f + len(files), total_l + lines
    block = "\n".join([A, f"Relevé automatique du {datetime.now():%d/%m/%Y à %H:%M} : **{total_f} fichiers, {total_l} lignes** (hors racine et données brutes).", "",
                       "| Dossier | Fichiers | Lignes | Contenu |", "|---|---|---|---|", *rows, B])
    f = ROOT / "PROJECT_STATUS.md"
    text = f.read_text(encoding="utf-8")
    text = text[:text.index(A)] + block + text[text.index(B) + len(B):] if A in text else text + "\n## Inventaire du dossier\n\n" + block + "\n"
    f.write_text(text, encoding="utf-8", newline="\n")
    print(block)


if __name__ == "__main__":
    main()
