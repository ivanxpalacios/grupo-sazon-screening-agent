"""Creates or updates the local copy of the postal code catalog (data/postal-codes-cdmx.csv).

    uv run python scripts/update_catalog.py              # downloads Mexico City's official file
    uv run python scripts/update_catalog.py FILE.txt     # uses a file downloaded by hand

The official file is Correos de México's Catalog of Postal Codes, in TXT format: a notice line, a
header line and one row per colonia, with fields separated by "|". A file of the whole country
also works: only Mexico City's rows are kept. Its notice forbids distributing it, so the copy is
ignored by git. The agent never downloads anything: only this script does.
"""

import html
import http.cookiejar
import io
import re
import ssl
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import truststore

from sazi.cli import CATALOG, ROOT
from sazi.zones import OFFICIAL_PAGE, CatalogRow, write_catalog

MEXICO_CITY_STATE = "09"
TIMEOUT_SECONDS = 60


def main(argv: list[str]) -> int:
    if len(argv) > 1:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        data = Path(argv[0]).read_bytes() if argv else download()
        rows = parse(text_of(data))
    except (OSError, ValueError) as e:
        print(f"No se pudo crear el catálogo: {e}", file=sys.stderr)
        if not argv:
            print(
                f"Descárgalo a mano en formato TXT desde {OFFICIAL_PAGE}\n"
                "y pásaselo al script: uv run python scripts/update_catalog.py ruta/al/archivo.txt",
                file=sys.stderr,
            )
        return 1
    write_catalog(CATALOG, rows)
    postal_codes = len({row.postal_code for row in rows})
    print(f"{CATALOG.relative_to(ROOT)}: {len(rows)} colonias, {postal_codes} códigos postales.")
    return 0


def download() -> bytes:
    """Fills in the official page's form for Mexico City in TXT format, as a browser would."""
    # The system's certificates: some Python installs come without any.
    context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=context),
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
    )
    opener.addheaders = [("User-Agent", "Mozilla/5.0")]
    with opener.open(OFFICIAL_PAGE, timeout=TIMEOUT_SECONDS) as response:
        page = response.read().decode("utf-8", errors="replace")
    form = {
        name: _hidden_value(page, name)
        for name in ("__VIEWSTATE", "__VIEWSTATEGENERATOR", "__EVENTVALIDATION")
    }
    form |= {
        "__EVENTTARGET": "", "__EVENTARGUMENT": "", "__LASTFOCUS": "",
        "cboEdo": MEXICO_CITY_STATE, "rblTipo": "txt", "btnDescarga.x": "1", "btnDescarga.y": "1",
    }
    body = urllib.parse.urlencode(form).encode()
    with opener.open(OFFICIAL_PAGE, data=body, timeout=TIMEOUT_SECONDS) as response:
        return bytes(response.read())


def _hidden_value(page: str, name: str) -> str:
    match = re.search(rf'id="{name}"\s+value="([^"]*)"', page)
    if match is None:
        raise ValueError(f"la página oficial ya no tiene el campo {name}; quizá cambió")
    return html.unescape(match.group(1))


def text_of(data: bytes) -> str:
    """The file's text: from a ZIP with a single TXT, or the TXT itself, in Latin-1 or UTF-8."""
    if data.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = [n for n in archive.namelist() if n.lower().endswith(".txt")]
            if len(names) != 1:
                raise ValueError("el ZIP no tiene exactamente un archivo TXT")
            data = archive.read(names[0])
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def parse(text: str) -> list[CatalogRow]:
    """Mexico City's rows (postal code, colonia, alcaldía), in the file's order."""
    lines = text.splitlines()
    header = next((i for i, line in enumerate(lines[:5]) if line.startswith("d_codigo|")), None)
    if header is None:
        raise ValueError("no parece el catálogo de Correos de México en formato TXT")
    columns = lines[header].split("|")
    code, colonia, alcaldia, state = (
        columns.index(c) for c in ("d_codigo", "d_asenta", "D_mnpio", "c_estado")
    )
    rows = []
    for line in lines[header + 1 :]:
        fields = line.split("|")
        if len(fields) == len(columns) and fields[state] == MEXICO_CITY_STATE:
            rows.append(CatalogRow(fields[code], fields[colonia].strip(), fields[alcaldia].strip()))
    if not rows:
        raise ValueError("el archivo no tiene filas de la Ciudad de México")
    return rows


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
