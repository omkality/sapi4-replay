"""Per-process registry values consumed by each speech engine."""

from app.voices.catalog import Pack
from app.voices.packages import folder


def settings(pack: Pack) -> dict[str, dict[str, str]]:
    if pack.library == "msttssyn.dll":
        return {r"Software\Microsoft\MSTTS": {"InstallDir": str(folder(pack))}}
    if not pack.lh:
        return pack.registry
    return _tts3000(pack)


def _tts3000(pack: Pack) -> dict[str, dict[str, str]]:
    lang, code = pack.lh["language"], pack.lh["code"]
    prefix = pack.id[-3:].upper()
    base = "SOFTWARE\\L&H\\TTS\\V6.0\\"
    speakers = {"Language": lang}
    keys = {
        base + "Engines": {lang: f"{prefix}CT160.dll"},
        base + "System": {
            "User Dictionary Engine": "ttsdct32.dll",
            "UDCT Version": "6.00",
            "TTS Manager": "ttsmgr32.dll",
        },
        base + "Voice\\" + code: speakers,
        base + "TPP\\" + code: {"Language": lang, "CTX_TEXT": pack.lh["text"], "CTX_EMAIL": pack.lh["email"]},
    }
    for item in pack.voices.values():
        guid = "{" + item["mode"].upper() + "}"
        speakers[item["name"]] = guid
        female = item["gender"] == "Female"
        keys[rf"CLSID\{guid}\MiscInfo"] = {
            "Name": prefix + ("VF160.dll" if female else "VM160.dll"),
            "Voice Type": item["gender"],
            "Age": "Adult",
            "Data File": "None",
            "Version": "V6.00",
        }
    for kind, filename, title, command in (
        ("text", "TXT60", "Normal Text Processing", "Text"),
        ("email", "EML60", "E-Mail Pre-Processing", "EMail"),
    ):
        keys[rf"CLSID\{pack.lh[kind]}\MiscInfo"] = {
            "Name": f"{prefix}{filename}.dll",
            "Description": title,
            "Version": "V6.00",
            "Command": command,
            "Manufacturer": "Lernout & Hauspie",
        }

    # Russian and Korean also load the US English grapheme-to-phoneme dictionary.
    dictionaries = [(prefix, "RUR_N" if prefix == "RUR" else code, lang)]
    if prefix in ("KOK", "RUR"):
        dictionaries.append(("ENU", "ENG_USA", "American English"))
    for stem, key, language in dictionaries:
        keys[rf"SOFTWARE\L&H\G2P\{key}\V3.00"] = {
            "Language": language,
            "Name": f"{stem}G2P60.dll",
            "Original Language": language,
            "Current Version": "3.0",
            "TTS Version": "V6.00",
        }
    if prefix == "JPJ":
        keys[base + r"TPP\JPN_J\PARSER"] = {"Name": "jpjprs60.dll"}
    return keys
