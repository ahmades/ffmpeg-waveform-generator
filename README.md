# FFmpeg Waveform Generator

Generate a waveform image or a video containing the waveform, source audio, and a moving playhead. The waveform is rendered from the selected audio range.

## Requirements

- Bash
- `getopt`, `ffmpeg`, `ffprobe`, and `jq` (the script reports missing dependencies before processing)
- YAD, `tail`, and `setsid` for the optional graphical form
- FFmpeg `drawbox` and `drawtext` filters to use the optional time axis. `drawtext` is commonly built with FreeType support.

## Usage

1. Create a JSON configuration file (see the example below).
2. Run the script with the config path:

```bash
./src/generate_waveform.sh --config ./config.json
```

Use `-c` instead of `--config`, or pass `-h`/`--help` to print usage.

### YAD form

Launch the graphical form with:

```bash
./yad/yad_waveform_generator.sh
```

This requires YAD. The form opens by itself; use the `Log` button to open the
live generator log in a separate window while keeping the form open. This avoids
YAD's X11-only embedded notebook mode and works on Wayland. Color
picker buttons are paired with editable color values so FFmpeg color syntax and
`rainbow` can be entered directly. Boolean options use aligned switch controls.
Load, Save, Save as, Generate, Stop, Log, and Exit are grouped in the dialog's
bottom button bar. The form reopens with its current values after each action. Generate
uses the current form values and a per-session config under `/tmp`, independently
of Load, Save, or Save as.

The script writes to the path in `output`, replacing an existing file at that path.

## Configuration

| Key | Type | Default | Description |
| --- | --- | --- | --- |
| `input` | string | required | Path to an audio input readable by FFmpeg. |
| `output` | string | required | Output path. Recognized video extensions are `.avi`, `.m4v`, `.mkv`, `.mov`, `.mp4`, and `.webm`; other extensions produce a single-frame output. |
| `width` | number | `600` | Output width in pixels. |
| `height` | number | `200` | Output height in pixels. When `show_time_axis` is enabled, height must exceed 32 pixels. |
| `amplitude_scale` | string | `lin` | Waveform scale: `lin`, `log`, `sqrt`, or `cbrt`. |
| `background_color` | string | transparent black | Background color. Accepts FFmpeg color names, `RRGGBB` or `RRGGBBAA` (with or without `#`), `rgb(r,g,b)`, or `rgba(r,g,b,a)`. |
| `waveform_color` | string | white | Waveform color. Accepts FFmpeg color names, `RRGGBB` or `RRGGBBAA` (with or without `#`), `rgb(r,g,b)`, `rgba(r,g,b,a)`, or `rainbow`. |
| `axis_color` | string | `white` | Time-axis line, ticks, and label color. Accepts FFmpeg color names, `RRGGBB` or `RRGGBBAA` (with or without `#`), `rgb(r,g,b)`, or `rgba(r,g,b,a)`. |
| `marker_color` | string | `yellow` | Moving video playhead color. Accepts FFmpeg color names, `RRGGBB` or `RRGGBBAA` (with or without `#`), `rgb(r,g,b)`, or `rgba(r,g,b,a)`. |
| `split_channel` | boolean | `false` | Render stereo channels in separate vertical halves. Requires stereo audio. |
| `start_time` | number | `0` | Start of the selected audio range, in seconds. |
| `end_time` | number or `null` | `null` | End of the selected range, in seconds. `null` uses the end of the input. Must be greater than `start_time`. |
| `show_time_axis` | boolean | `false` | Add a labeled time axis with major and minor ticks below the waveform. The axis also appears on image output. |
| `quiet` | boolean | `true` | Suppress FFmpeg progress and log output. |

Color channel values in `rgb()` and `rgba()` must be from 0 to 255. The alpha value in `rgba()` must be from 0 to 1. `rainbow` is available only for `waveform_color`. Named colors are validated using the installed FFmpeg build.

## Example

```json
{
  "input": "./audio.mp3",
  "output": "./waveform.mp4",
  "width": 1200,
  "height": 200,
  "amplitude_scale": "lin",
  "background_color": "black",
  "waveform_color": "#40c0ff",
  "axis_color": "white",
  "marker_color": "yellow",
  "split_channel": false,
  "start_time": 0,
  "end_time": null,
  "show_time_axis": true,
  "quiet": false
}
```

Video outputs include the selected audio and a yellow playhead that advances across the waveform. Video is rendered at 60 fps. Image outputs contain one static waveform frame; when the time axis is enabled, it labels the selected range.
