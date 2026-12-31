# ruff: noqa
"""One-off demo video tool (CL-111 to CL-113); written fast during the 2026-11-12 recording, style checks off."""
import re, sys, unicodedata
from faster_whisper import WhisperModel

B = r'C:\Users\you\AppData\Local\Temp\claude\745573d253521210\6185ee80-63be-4951-a3a2-8e84e9a93e1b\scratchpad\build'
ROOT = r'C:\Users\you\projects\khadijah\data\whisper-models'
model = WhisperModel('small', device='cpu', compute_type='int8', cpu_threads=0, download_root=ROOT, local_files_only=True)


def words(t):
    t = unicodedata.normalize('NFKD', t.lower())
    t = ''.join(c for c in t if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9']+", t)


EXPECT = {
    'part_en.mp4': ('en', [
        "Wa Alaikum Assalam, sir. How may I help you today?",
        "It is 85°F in Springfield right now, sir, feeling like 96°F, with overcast skies, 84 percent humidity and a light wind of 8 mph.",
        "Sir, I looked at the days from Thursday, 12 November through Sunday, 15 November. There are no events on your calendar for that stretch",
        "You have no open tasks at the moment, sir. Anything else?",
        'In Swahili, you say "Asante," sir. For more than one person, say "Asanteni." Anything else?',
        "You are most welcome, sir. Anything else?",
    ]),
    'part_es.mp4': ('es', [
        "Soy Khadijah, su asistente personal y su Golden Child favorita. ¿Algo más, sir?",
        "Hace unos 84 °F en Springfield, con cielo nublado y 87 % de humedad, y la sensación térmica ronda los 96 °F. El viento sopla a unas 5 mph y no hay lluvia registrada. ¿Algo más, sir?",
        "De nada, sir. Que tenga un buen día.",
    ]),
    'part_pt.mp4': ('pt', [
        "Sou a Khadijah, sua assistente pessoal e sua Golden Child favorita. Algo mais, sir?",
        "Em Springfield está em torno de 84 °F, com céu nublado e umidade de 87 %, e a sensação térmica chega a cerca de 96 °F. O vento sopra a uns 5 mph e não há chuva registrada. Algo mais, sir?",
        "De nada, sir. Tenha um bom dia.",
    ]),
}

for fn, (lang, lines) in EXPECT.items():
    segs, info = model.transcribe(B + '\\' + fn, language=lang, beam_size=1, vad_filter=False)
    heard = ' '.join(s.text for s in segs)
    hw = set(words(heard))
    print('====', fn, lang, 'transcript chars', len(heard))
    print('   ', heard[:400].replace('\n', ' '))
    for line in lines:
        w = words(line)
        hit = sum(1 for x in w if x in hw)
        print('  %2d/%2d words found (%.0f%%): %s' % (hit, len(w), 100.0 * hit / max(1, len(w)), line[:70]))
