# ruff: noqa
"""One-off demo video tool (CL-111 to CL-113); written fast during the 2026-11-12 recording, style checks off."""
import os, subprocess, sys

S = r'C:\Users\you\AppData\Local\Temp\claude\745573d253521210\6185ee80-63be-4951-a3a2-8e84e9a93e1b\scratchpad'
V = r'C:\Users\you\Videos\KhadijahDemo'
B = os.path.join(S, 'build')
os.makedirs(B, exist_ok=True)
os.chdir(B)

EN = os.path.join(V, '2026-11-12 17-03-04.mp4')
ES = os.path.join(V, '2026-11-12 18-54-29.mp4')
PT = os.path.join(V, '2026-11-12 18-56-15.mp4')
TESTS = sys.argv[1] if len(sys.argv) > 1 else '1,403'
CLOSE_ONLY = len(sys.argv) > 2 and sys.argv[2] == 'close'  # remake only the closing card, reuse the three language parts


def srt_time(t):
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return '%02d:%02d:%06.3f' % (h, m, s)


def write_srt(name, cues):
    with open(name, 'w', encoding='utf-8') as f:
        for i, (a, b, text) in enumerate(cues, 1):
            f.write('%d\n%s --> %s\n%s\n\n' % (i, srt_time(a).replace('.', ','), srt_time(b).replace('.', ','), text))


write_srt('es.srt', [
    (4.0, 7.0, 'You: Hello Khadijah, introduce yourself in two words.'),
    (7.0, 18.5, "Khadijah: I'm Khadijah, your personal assistant and your favorite Golden Child. Anything else, sir?"),
    (19.0, 22.0, "You: What's the weather like in Springfield today?"),
    (22.0, 32.5, 'Khadijah: About 84°F in Springfield, cloudy, 87% humidity, feels like 96°F. Wind about 5 mph, no rain. Anything else, sir?'),
    (33.0, 36.0, 'You: Thank you very much, Khadijah.'),
    (36.0, 46.5, "Khadijah: You're welcome, sir. Have a good day."),
])
write_srt('pt.srt', [
    (5.0, 8.0, 'You: Hello Khadijah, introduce yourself in two words.'),
    (8.0, 18.5, "Khadijah: I'm Khadijah, your personal assistant and your favorite Golden Child. Anything else, sir?"),
    (19.0, 22.0, "You: How's the weather in Springfield today?"),
    (22.0, 34.5, 'Khadijah: Around 84°F in Springfield, cloudy, 87% humidity, feels like 96°F. Wind about 5 mph, no rain. Anything else, sir?'),
    (35.0, 38.0, 'You: Thank you very much, Khadijah.'),
    (38.0, 47.0, "Khadijah: You're welcome, sir. Have a good day."),
])

STYLE = "Alignment=2,FontName=Segoe UI,FontSize=11,Outline=1,Shadow=0,MarginV=45,PrimaryColour=&H00FFFFFF&,OutlineColour=&H00000000&,BorderStyle=1"
ENC = ['-c:v', 'h264_nvenc', '-preset', 'p5', '-rc', 'vbr', '-cq', '19', '-b:v', '40M', '-maxrate', '60M',
       '-pix_fmt', 'yuv420p', '-r', '30', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2']
FONT = 'C\\:/Windows/Fonts/segoeuib.ttf'


def run(args, label):
    print('RUN', label, flush=True)
    r = subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error'] + args)
    if r.returncode != 0:
        print('FAILED', label, flush=True)
        sys.exit(1)


# English: three kept pieces, opening text over the first 3 seconds
fc = (
    '[0:v]trim=start=0:end=68,setpts=PTS-STARTPTS[v1];[0:a]atrim=start=0:end=68,asetpts=PTS-STARTPTS[a1];'
    '[0:v]trim=start=113.8:end=139.5,setpts=PTS-STARTPTS[v2];[0:a]atrim=start=113.8:end=139.5,asetpts=PTS-STARTPTS[a2];'
    '[0:v]trim=start=142.4:end=344,setpts=PTS-STARTPTS[v3];[0:a]atrim=start=142.4:end=344,asetpts=PTS-STARTPTS[a3];'
    '[v1][a1][v2][a2][v3][a3]concat=n=3:v=1:a=1[vc][ac];'
    "[vc]drawtext=fontfile='%s':text='Khadijah. Built from scratch.':fontsize=110:fontcolor=white:"
    "box=1:boxcolor=black@0.55:boxborderw=40:x=(w-text_w)/2:y=h*0.18:enable='between(t,0.3,3.3)'[vo]" % FONT
)
if not CLOSE_ONLY:
    run(['-i', EN, '-filter_complex', fc, '-map', '[vo]', '-map', '[ac]'] + ENC + ['part_en.mp4'], 'english')
    run(['-ss', '14', '-to', '62', '-i', ES, '-vf', "subtitles=es.srt:original_size=3840x2160:force_style='%s'" % STYLE] + ENC + ['part_es.mp4'], 'spanish')
    run(['-ss', '14', '-to', '62', '-i', PT, '-vf', "subtitles=pt.srt:original_size=3840x2160:force_style='%s'" % STYLE] + ENC + ['part_pt.mp4'], 'portuguese')

closing = (
    "drawtext=fontfile='%s':text='KHADIJAH':fontsize=200:fontcolor=white:x=(w-text_w)/2:y=h*0.34,"
    "drawtext=fontfile='%s':text='Your own assistant, on your own system.  %s tests passing.':fontsize=80:fontcolor=0xcfe3f0:x=(w-text_w)/2:y=h*0.55,"
    "drawtext=fontfile='%s':text='Built with Claude':fontsize=64:fontcolor=0x9fb8c8:x=(w-text_w)/2:y=h*0.66"
    % (FONT, FONT, TESTS, FONT)  # commas are safe inside the single quotes (the old card's "1,403" drew fine)
)
run(['-f', 'lavfi', '-i', 'color=c=0x0b1620:s=3840x2160:d=5:r=30', '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
     '-t', '5', '-vf', closing] + ENC + ['part_close.mp4'], 'closing card')

with open('list.txt', 'w') as f:
    for p in ('part_en.mp4', 'part_es.mp4', 'part_pt.mp4', 'part_close.mp4'):
        f.write("file '%s'\n" % p)
run(['-f', 'concat', '-safe', '0', '-i', 'list.txt', '-c', 'copy', 'master_4k.mp4'], 'join 4k master')
run(['-i', 'master_4k.mp4', '-vf', 'scale=1920:1080', '-c:v', 'h264_nvenc', '-preset', 'p5', '-rc', 'vbr', '-cq', '21', '-b:v', '12M',
     '-pix_fmt', 'yuv420p', '-c:a', 'copy', 'copy_1080p.mp4'], '1080p copy')
print('ALL DONE', flush=True)
