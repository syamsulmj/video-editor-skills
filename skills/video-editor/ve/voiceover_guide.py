"""Optional AI voice (Chatterbox Multilingual, MIT) used only as a tone guide for the person who will record."""
import json
from pathlib import Path

from . import machine, profile, voiceover

# Chatterbox reads English words inside Malay badly. Spell them the way a Malay speaker says them.
PHONETIC_MS = {"customer": "kastomer", "WhatsApp": "Wasap", "settle": "setel", "transfer": "trensfer", "booking": "buking"}
INSTALL = 'uv pip install chatterbox-tts "setuptools<81"'


def blocked(settings: dict, info: dict) -> str:
    if info["profile"] != "full":
        return info.get("ai_voice_note") or ("AI voice is off on this computer. Record your voice on your phone, "
                                              "or run the voice step on a laptop.")
    if settings.get("ai_voice") != "on":
        return "AI voice is off. Turn it on with: ve profile set ai_voice on"
    return ""


def prepare(text: str, language: str, extra: dict | None = None) -> str:
    table = {**(PHONETIC_MS if language == "ms" else {}), **(extra or {})}
    for word, spoken in table.items():
        text = text.replace(word, spoken)
    return text


def device() -> str:
    import torch
    if torch.backends.mps.is_available():
        return "mps"
    return "cuda" if torch.cuda.is_available() else "cpu"


def run(args, plan, brand, work: Path):
    settings = profile.load()[0]
    why = blocked(settings, machine.settings())
    if why:
        print(why)
        return 1
    if args.reference and not args.i_have_consent:
        print("Copying a voice needs that person's consent. Add --i-have-consent only if they agreed.")
        return 1
    try:
        import torchaudio as ta
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    except ImportError:
        print(f"The AI voice needs Chatterbox. Install it with: {INSTALL}\n"
              "(The setuptools pin fixes a Mac error: 'NoneType' object is not callable.)")
        return 1
    language = args.lang or plan.get("language", "en")
    model = ChatterboxMultilingualTTS.from_pretrained(device=device())  # the inaudible watermark stays on
    folder = work / "guide"
    folder.mkdir(exist_ok=True)
    for n, line in enumerate(voiceover.lines_of(plan), 1):
        text = prepare(line["text"], language, brand.get("pronounce"))
        wav = model.generate(text, language_id=language, **({"audio_prompt_path": args.reference} if args.reference else {}))
        ta.save(str(folder / f"line-{n:02d}.wav"), wav, model.sr)
        print(f"Line {n}: {text}")
    print(f"Saved in {folder}. This is a guide for tone and pace. Record the real voice yourself.")
