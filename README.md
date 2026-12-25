# FFmpeg Waveform Generator

[![Static analysis](https://img.shields.io/github/actions/workflow/status/ahmades/ffmpeg-waveform-generator/shell-quality-checks.yml?branch=main&event=push&job=Static%20analysis&label=static%20analysis)](https://github.com/ahmades/ffmpeg-waveform-generator/actions/workflows/shell-quality-checks.yml)
[![Formatting](https://img.shields.io/github/actions/workflow/status/ahmades/ffmpeg-waveform-generator/shell-quality-checks.yml?branch=main&event=push&job=Formatting&label=formatting)](https://github.com/ahmades/ffmpeg-waveform-generator/actions/workflows/shell-quality-checks.yml)
[![Spelling](https://img.shields.io/github/actions/workflow/status/ahmades/ffmpeg-waveform-generator/repository-quality-checks.yml?branch=main&event=push&job=Spelling&label=spelling)](https://github.com/ahmades/ffmpeg-waveform-generator/actions/workflows/repository-quality-checks.yml)
[![Unit tests](https://img.shields.io/endpoint?url=https%3A%2F%2Fahmades.github.io%2Fffmpeg-waveform-generator%2Fbadges%2Ftests.json&cacheSeconds=300)](https://ahmades.github.io/ffmpeg-waveform-generator/test/ffmpeg-waveform-generator/unit/report.html)
[![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fahmades.github.io%2Fffmpeg-waveform-generator%2Fbadges%2Fcoverage.json&cacheSeconds=300)](https://ahmades.github.io/ffmpeg-waveform-generator/coverage/ffmpeg-waveform-generator/unit/html/index.html)
[![GTK tests](https://img.shields.io/endpoint?url=https%3A%2F%2Fahmades.github.io%2Fffmpeg-waveform-generator%2Fbadges%2Fgtk-tests.json&cacheSeconds=300)](https://ahmades.github.io/ffmpeg-waveform-generator/test/gtk/unit/report.html)
[![GTK coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fahmades.github.io%2Fffmpeg-waveform-generator%2Fbadges%2Fgtk-coverage.json&cacheSeconds=300)](https://ahmades.github.io/ffmpeg-waveform-generator/coverage/gtk/html/index.html)

Generate a waveform image or a video containing the waveform, source audio, and a moving playhead. The waveform is rendered from the selected audio range.

https://github.com/user-attachments/assets/2bea43cb-001d-4264-9a11-62028aaa187e

## Requirements

- Bash
- Command line usage: `getopt`, `ffmpeg`, `ffprobe`, `jq`, and `mimetype`.
- Optional graphical YAD form: `yad`, `setsid`, `flock`, and everything required by command line usage.
- Optional GTK form: Python 3, GTK 3, PyGObject, and everything required by command line usage. On Debian/Ubuntu, install `python3-gi` and `gir1.2-gtk-3.0`.
- Demo workflow: `abc2midi`, `fluidsynth`, `envsubst`, and everything required by command line usage.
- FFmpeg `drawbox` and `drawtext` filters to use the optional time axis. `drawtext` is commonly built with FreeType support.

All scripts reports missing dependencies before processing.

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

| Button   | Action                                                                                                                               |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| Load     | Choose a JSON configuration file and fill the form with its values.                                                                  |
| Save     | Save the current values to the loaded or previously saved path. If there is no such path yet, prompts for one.                       |
| Save as  | Choose a path and save the current values there.                                                                                     |
| Generate | Start generation using the current form values. The form stays open, and generation runs independently of saved configuration files. |
| Stop     | Stop a running generation, if any.                                                                                                   |
| Log      | Open the live generator log in a separate window.                                                                                    |
| Exit     | Close the form and stop any generation or log window started by it.                                                                  |

After Load, Save, Save as, or Generate, the form reopens with its current
values. Generate uses a per-session config under `/tmp`, independently of Load,
Save, or Save as.

The script writes to the path in `output`, replacing an existing file at that path.

### GTK form

Launch the GTK graphical form with the system Python 3:

```bash
python3 /path/to/ffmpeg-waveform-generator/gtk/gui.py
```

This frontend requires GTK 3 and PyGObject in addition to the command-line
generator dependencies. Install the GTK bindings from your Linux distribution's
package manager; for example, on Debian/Ubuntu:

```bash
sudo apt install python3-gi gir1.2-gtk-3.0
```

The form remains open while generation runs in the background. Its log is shown
in the window, and the Stop button can terminate the running generator. Each
color row has a picker and an editable FFmpeg color value. The text value is
used for saving and generation; values the GTK color picker cannot represent
remain editable and disable the picker until a representable color is entered.
The View output button opens an existing output file with the desktop's default
application and is disabled while generation is running.

### Docker

From the directory containing `config.json` and its input files, run:

```bash
docker run --rm \
  --volume "$PWD:/work" \
  ghcr.io/ahmades/ffmpeg-waveform-generator:latest \
  --config /work/config.json
```

The current directory is mounted at `/work`, which is also the container's working directory. Paths such as `./input.mp3` and `./output.png` in the config resolve inside that mounted directory.

On Linux, add `--user "$(id -u):$(id -g)"` after `--rm` to have generated files owned by your host user.

## Configuration

| Key                | Type             | Default           | Description                                                                                                                                                                                                                                                                                                                           |
| ------------------ | ---------------- | ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `input`            | string           | required          | Path to an audio file readable by the installed FFmpeg build, such as `.wav`, `.mp3`, `.ogg`, or `.flac`. Supported formats and codecs depend on that build; see [FFmpeg format documentation](https://ffmpeg.org/ffmpeg-formats.html).                                                                                               |
| `output`           | string           | required          | Output file path. Use an FFmpeg-supported format such as `.png`, `jpeg`, `.webp` or `avif` for a single-frame waveform, or `.avi`, `.m4v`, `.mkv`, `.mov`, `.mp4`, or `.webm` for video with audio and a moving playhead. See [FFmpeg format documentation](https://ffmpeg.org/ffmpeg-formats.html) for additional supported formats. |
| `width`            | number           | `600`             | Output width in pixels.                                                                                                                                                                                                                                                                                                               |
| `height`           | number           | `200`             | Output height in pixels. When `show_time_axis` is enabled, height must exceed 32 pixels.                                                                                                                                                                                                                                              |
| `amplitude_scale`  | string           | `lin`             | Allowed scales: `lin`, `log`, `sqrt`, or `cbrt`.                                                                                                                                                                                                                                                                                      |
| `background_color` | string           | transparent black | Background color. Accepts FFmpeg color names, `RRGGBB` or `RRGGBBAA` (with or without `#`), `rgb(r,g,b)`, or `rgba(r,g,b,a)`.                                                                                                                                                                                                         |
| `waveform_color`   | string           | white             | Waveform color. Accepts FFmpeg color names, `RRGGBB` or `RRGGBBAA` (with or without `#`), `rgb(r,g,b)`, `rgba(r,g,b,a)`, or `rainbow`.                                                                                                                                                                                                |
| `axis_color`       | string           | `white`           | Time-axis line, ticks, and label color. Accepts FFmpeg color names, `RRGGBB` or `RRGGBBAA` (with or without `#`), `rgb(r,g,b)`, or `rgba(r,g,b,a)`.                                                                                                                                                                                   |
| `marker_color`     | string           | `yellow`          | Moving video playhead color. Accepts FFmpeg color names, `RRGGBB` or `RRGGBBAA` (with or without `#`), `rgb(r,g,b)`, or `rgba(r,g,b,a)`.                                                                                                                                                                                              |
| `split_channel`    | boolean          | `false`           | Render stereo channels in separate vertical halves. Requires stereo audio.                                                                                                                                                                                                                                                            |
| `start_time`       | number           | `0`               | Start of the selected audio range, in seconds.                                                                                                                                                                                                                                                                                        |
| `end_time`         | number or `null` | `null`            | End of the selected range, in seconds. `null` uses the end of the input. Must be greater than `start_time`.                                                                                                                                                                                                                           |
| `show_time_axis`   | boolean          | `false`           | Add a labeled time axis with major and minor ticks below the waveform. The axis also appears on image output.                                                                                                                                                                                                                         |
| `quiet`            | boolean          | `true`            | Suppress FFmpeg progress and log output.                                                                                                                                                                                                                                                                                              |

Color channel values in `rgb()` and `rgba()` must be from 0 to 255. The alpha value in `rgba()` must be from 0 to 1. `rainbow` is available only for `waveform_color`. Named colors are validated using the installed FFmpeg build.

## Docker

### Tagging

The default `latest` tag tracks `main`. Release branches named `release/v1.2.3` publish the semver tags `1.2.3`, `1.2`, and `1`. Every image also receives an immutable `sha-<12-character-SHA>` tag.

### Local image build

Build the image from the repository root:

```bash
docker build --file docker/Dockerfile --tag ffmpeg-waveform-generator:local .
```

The image runs only the command-line generator. YAD and the demo-workflow tools are not included.

## Testing and coverage

### GTK Python tests

The Python test dependencies, including pytest, pytest-cov, and pytest-html, are declared in the `test` dependency group in [pyproject.toml](pyproject.toml). Install GTK bindings from the operating system packages as described in [GTK form](#gtk-form). On Debian or Ubuntu, also install `python3-venv`, `xauth`, and `xvfb`. To keep the GTK bindings visible while installing the test tools in an isolated environment, create and activate a system-site-packages virtual environment:

```bash
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install --group test
mkdir -p reports/gtk/unit reports/gtk/coverage
xvfb-run -a python -m pytest
```

The pre-commit pytest hook uses the active Python environment so it can access the system GTK bindings. Keep the environment activated when running pre-commit or committing.

The [Bashunit](https://bashunit.com/) framework is used to perform unit and integration tests, and to measure coverage. Follow [these instructions](https://bashunit.com/installation#installation) to install Bashunit. Various installation options are available. Here the [shell installer](https://bashunit.com/installation#install-sh) is used:

```bash
curl -fsSL https://bashunit.com/install.sh | bash -s "$HOME/.local/bin"
```

Ro run all the tests, use

```bash
"$HOME/.local/bin/bashunit"
```

To run the unit tests only, use

```bash
"$HOME/.local/bin/bashunit" --suite ffmpeg-waveform-generator-unit-test
```

This will also estimate the coverage.

To run the integration tests only, use

```bash
"$HOME/.local/bin/bashunit" --suite ffmpeg-waveform-generator-integration-test
```

To run tests for repository CI scripts, use

```bash
"$HOME/.local/bin/bashunit" --suite ci-scripts
```

### Integration-test prerequisites

The integration suite requires:

- FFmpeg, `ffprobe`, `jq`, `mimetype`, and `envsubst`
- `mediainfo` for validating the generated demo formats
- `/usr/share/soundfonts/FluidR3_GM.sf2` for the demo workflow
- `abc2midi`, `fluidsynth`, and GNU `parallel` for synthesizing and generating the demo outputs

On Debian/Ubuntu, these may be provided by `ffmpeg`, `jq`, `gettext-base`, `file`, `mediainfo`, `abc2midi`, `fluidsynth`, `parallel`, and `fluid-soundfont-gm`. Package names vary by distribution.

## Demo Workflows

### Basic

The basic demo uses the sample audio and two fixed configurations in `demo/basic/assets/` to generate one waveform image and one video. Run either script from the repository root:

```bash
./demo/basic/native/run.sh
```

To run the same configurations with Docker instead:

```bash
./demo/basic/docker/run.sh
```

The native script requires the command-line dependencies listed above. The Docker script uses `ghcr.io/ahmades/ffmpeg-waveform-generator:latest` and Docker; it mounts the demo assets read-only.

Both scripts write to `/tmp/ffmpeg-wave-form-generator-demo-basic/output.png` and `/tmp/ffmpeg-wave-form-generator-demo-basic/output.mp4`. They intentionally share these paths, so whichever script runs last replaces the previous outputs.

### Advanced

This workflow demonstrates the genartion of waveforms using common combinations of audio input formats
and image/video output formats.

For the usage, run from the repository

```bash
./demo/advanced/run_example.sh help
```

To generate waveforms, run

```bash
SOUNDFONT="/usr/share/soundfonts/FluidR3_GM.sf2" ./demo/advanced/run_example.sh run --work-dir /tmp/waveform-demo
```

`SOUNDFONT` can be exported rather than passed to the script. More information regarding this variable is provided below. Another variable that can be set or exported is `VIDEO_END_TIME`. If not set, `VIDEO_END_TIME=10` (s) is used. The purpose of this variable is to shorten the run time while generating meaningful video output.

The required `--work-dir` path contains generated MIDI, input audio, matrix configurations, and waveform outputs. There is no default work directory. To remove the generated files while keeping unrelated files in that directory, run

```bash
./demo/advanced/run_example.sh clean --work-dir /tmp/waveform-demo
```

### Audio sample generation

Audio file generation is not normally part of the usage. The script creates a (hopefully) original, non-copyrighted audio sample for the purpose of demonstration. In a typical workflow, the user provides a pre-existing audio file.

The script uses `abc2midi` to convert the ABC tune `demo/advanced/assets/sample/sample.abc` to
`<work-dir>/sample/midi/sample.mid`, then `fluidsynth` to synthesize
`<work-dir>/input/sample.wav`. This conversion requires a sound font. The script uses `FluidR3_GM.sf2`, which is available in `/usr/share/soundfonts` via the package `soundfont-fluid`. Adjust the `SOUNDFONT` environment if the sound fonts are stored elsewhere.

`ffmpeg` is then used to generate MP3, OGG, and FLAC from the WAV file
for use as inputs. The naming convention of the generated inputs is:

```text
<work-dir>/input/sample.<audio-format>
```

### Configurations generation

Two json configuration templates are made available. The image template `demo/advanced/assets/config/config_image_template.json`

```json
{
  "input": "<work-dir>/input/sample.${INPUT_AUDIO_FORMAT}",
  "output": "<work-dir>/output/waveform_from_${INPUT_AUDIO_FORMAT}.${OUTPUT_IMAGE_FORMAT}",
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

produces a dark orange single-channel waveform with logarithmic amplitude scaling. The whole duration of the sample is used. The video template `demo/advanced/assets/config/config_video_template.json`

```json
{
  "input": "<work-dir>/input/sample.${INPUT_AUDIO_FORMAT}",
  "output": "<work-dir>/output/waveform_from_${INPUT_AUDIO_FORMAT}.${OUTPUT_VIDEO_FORMAT}",
  "width": 1600,
  "height": 400,
  "amplitude_scale": "cbrt",
  "background_color": "rgb(0,0,0)",
  "waveform_color": "rainbow",
  "marker_color": "white",
  "axis_color": "#FFFFFF",
  "start_time": 0,
  "end_time": ${VIDEO_END_TIME},
  "show_time_axis": true,
  "split_channel": true,
  "quiet": false
}
```

produces a split-channel rainbow-coloured waveform with cubic-root amplitude scaling, with white playhead marker and time axis.

The environment variables in the values of the `input` and `output` keys are substituted with the selected work directory and format values:

- `WORK_DIR_JSON`: the JSON-escaped absolute path provided with `--work-dir`
- `INPUT_AUDIO_FORMAT`: `wav`, `mp3`, `ogg`, and `flac`
- `OUTPUT_IMAGE_FORMAT`: `png`, `jpeg`, `webp`, and `avif`
- `OUTPUT_VIDEO_FORMAT`: `avi`, `mkv`, `mov`, `mp4`, and `webm`
  So is the variable `VIDEO_END_TIME` in `demo/advanced/assets/config/config_video_template.json`.

With the default format lists, a matrix of 36 JSON configurations is created in `<work-dir>/config/matrix`:

- 16 image configurations: 4 input audio formats × 4 image output formats
- 20 videos configurations: 4 input audio formats × 5 video output formats
  The naming convention for the generated configurations is:

```text
<work-dir>/config/matrix/config_<audio-format>_to_<image-or-video-format>.json
```

The naming convention for the waveforms generated by `demo/advanced/run_example.sh` is:

```text
<work-dir>/output/waveform_from_<audio-format>.<image-or-video-format>
```

## Contributing

### Pre-commit hook

The repository provides a pre-commit hook that runs the shell quality checks and unit tests with coverage before each commit. Install [pre-commit](https://pre-commit.com/#installation), then activate the repository hook:

```bash
pre-commit install
```

To run it manually against the repository:

```bash
pre-commit run --all-files
```

Install the quality-check dependencies listed above and install Bashunit at `$HOME/.local/bin/bashunit` using the command in Testing and coverage. The hook runs these checks for every commit, not only checks for the staged files.
