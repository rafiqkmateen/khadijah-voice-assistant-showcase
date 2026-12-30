"""Count a video's frames with ffprobe, for the scripts here that cut The City's clips."""

import subprocess


def count_frames(ffprobe, path):
    """Return the number of frames in a video file, counted by the given ffprobe program."""
    out = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-count_frames",
            "-select_streams",
            "v",
            "-show_entries",
            "stream=nb_read_frames",
            "-of",
            "csv=p=0",
            path,
        ],
        capture_output=True,
        text=True,
    ).stdout
    return int(out.split()[0].split(",")[0])
