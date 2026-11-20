# FFmpeg Waveform Generator

Generate a waveform image or a video containing the waveform, source audio, and a moving playhead. The waveform is rendered from the selected audio range.

## Requirements

- Bash
- Command line usage: `getopt`, `ffmpeg`, `ffprobe`, and `jq` (the script reports missing dependencies before processing)
- Optional graphical YAD form: `yad`, `setsid` and `flock` (the script reports missing dependencies before processing)
- FFmpeg `drawbox` and `drawtext` filters to use the optional time axis. `drawtext` is commonly built with FreeType support.

## Usage

### Command line
1. Create a JSON configuration file (see the details below).
2. Run the script with the config path:

```bash
/path/to/ffmpeg-wave-generator/src/generate_waveform.sh --config /path/to/json/config
```

Use `-c` instead of `--config`. Pass `-h` or `--help` to print the usage and exit.

### YAD form

Launch the graphical form with:

```bash
/path/to/ffmpeg-wave-generator/yad/gui.sh
```

This requires YAD. The form opens by itself; use the `Log` button to open the
live generator log in a separate window while keeping the form open. This avoids
YAD's X11-only embedded notebook mode and works on Wayland. Color
picker buttons are paired with editable color values so FFmpeg color syntax and
`rainbow` can be entered directly. Boolean options use aligned switch controls.
Choosing a color in a picker writes its RGB value as `#RRGGBB` in the paired
editable field. Generation uses the editable field, so enter a value there to
use FFmpeg color syntax, alpha, or `rainbow` for the waveform. The buttons are
grouped in the dialog's bottom bar:

| Button | Action |
| --- | --- |
| Load | Choose a JSON configuration file and fill the form with its values. |
| Save | Save the current values to the loaded or previously saved path. If there is no such path yet, prompts for one. |
| Save as | Choose a path and save the current values there. |
| Generate | Start generation using the current form values. The form stays open, and generation runs independently of saved configuration files. |
| Stop | Stop a running generation, if any. |
| Log | Open the live generator log in a separate window. |
| Exit | Close the form and stop any generation or log window started by it. |

After Load, Save, Save as, or Generate, the form reopens with its current
values. Generate uses a per-session config under `/tmp`, independently of Load,
Save, or Save as.

The script writes to the path in `output`, replacing an existing file at that path.

## Configuration

| Key | Type | Default | Description |
| --- | --- | --- | --- |
| `input` | string | required | Path to an audio file readable by the installed FFmpeg build, such as `.wav`, `.mp3`, `.ogg`, or `.flac`. Supported formats and codecs depend on that build; see [FFmpeg format documentation](https://ffmpeg.org/ffmpeg-formats.html). |
| `output` | string | required | Output file path. Use an FFmpeg-supported format such as `.png`, `jpeg`, `.webp` or `avif` for a single-frame waveform, or `.avi`, `.m4v`, `.mkv`, `.mov`, `.mp4`, or `.webm` for video with audio and a moving playhead. See [FFmpeg format documentation](https://ffmpeg.org/ffmpeg-formats.html) for additional supported formats. |
| `width` | number | `600` | Output width in pixels. |
| `height` | number | `200` | Output height in pixels. When `show_time_axis` is enabled, height must exceed 32 pixels. |
| `amplitude_scale` | string | `lin` | Allowed scales: `lin`, `log`, `sqrt`, or `cbrt`. |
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

## Example Workflow

This workflow demonstrates the genartion of waveforms using common combinations of audio input formats
and image/video output formats.

Run it from the repository with:

```bash
SOUNDFONT="/usr/share/soundfonts/FluidR3_GM.sf2" ./example/run_example.sh
```
### Ausio sample generation
Audio file generation is not normally part of the usage. The script creates a (hopefully) original, non-copyrighted audio sample for the purpose of demonstration. In a typical workflow, the user provides a pre-existing audio file.

The script uses `abc2midi` to convert the ABC tune `example/sample/abc/sample.abc` to
`example/sample/midi/sample.mid`, then `fluidsynth` to synthesize
`example/input/sample.wav`. This conversion requires a sound font. The script uses `FluidR3_GM.sf2`, which is available in `/usr/share/soundfonts` via the package `soundfont-fluid`. Adjust the `SOUNDFONT` environment if the sound fonts are stored elsewhere.


 `ffmpeg` is then used to generate MP3, OGG, and FLAC from the WAV file
for use as inputs. The naming convention of the generated inputs is:
```text
example/input/sample.<audio-format>
```

Two json configuration templates are made available. The image template `example/config/template/config_image_template.json`
```json
{
  "input": "./input/sample.${INPUT_AUDIO_FORMAT}",
  "output": "./output/waveform_from_${INPUT_AUDIO_FORMAT}.${OUTPUT_IMAGE_FORMAT}",
  "width": 1600,
  "height": 400,
  "amplitude_scale": "log",
  "background_color": "rgba(0,0,0,0)",
  "waveform_color": "darkorange",
  "start_time": 0,
  "end_time": null,
  "split_channel": false,
  "quiet": false
}
```
produces a dark orange single-channel waveform with logarithmic amplitude scaling. The whole duration of the sample is used. The video template `example/config/template/config_video_template.json`
```json
{
  "input": "./input/sample.${INPUT_AUDIO_FORMAT}",
  "output": "./output/waveform_from_${INPUT_AUDIO_FORMAT}.${OUTPUT_VIDEO_FORMAT}",
  "width": 1600,
  "height": 400,
  "amplitude_scale": "cbrt",
  "background_color": "rgb(0,0,0)",
  "waveform_color": "rainbow",
  "marker_color": "white",
  "axis_color": "#FFFFFF",
  "start_time": 0,
  "end_time": 10,
  "show_time_axis": true,
  "split_channel": true,
  "quiet": false
}
```
produces a split-channel rainbow-coloured waveform with cubic-root amplitude scaling, with white playhead marker and time axis.

The environment variables in the values of the `input` and `output` keys are substituted with the following values:
- `INPUT_AUDIO_FORMAT`: `wav`, `mp3`, `ogg`, and `flac`
- `OUTPUT_IMAGE_FORMAT`: `png`, `jpeg`, `webp`, and `avif`
- `OUTPUT_VIDEO_FORMAT`: `avi`, `mkv`, `mov`, `mp4`, and `webm`

A matrix of 36 json configurations are created in `example/config/matrix`:
- 16 image configurations: 4 input audio formats × 4 image output formats
- 20 videos configurations: 4 input audio formats × 5 video output formats
The naming convention for the generated configurations is:
```text
example/config/matrix/config_<audio-format>_to_<image-or-video-format>.json
```
The naming convention for the waveforms generated by `src/run_example.sh` is:

```text
example/output/waveform_from_<audio-format>.<image-or-video-format>
```
