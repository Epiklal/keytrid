# hrir-71.wav

Head-related impulse responses for the 7.1 surround of headsets. 14 channels at 48 kHz, 512 samples each: left and right ear for FL, FR, FC, RL, RR, SL and SR (30°, 330°, 0°, 150°, 210°, 90°, 270° counterclockwise from the front).

Built with `python3 paket/hrir-erzeugen.py` from `MIT_KEMAR_normal_pinna.sofa` as shipped with libmysofa.

Source of the measurements: Bill Gardner and Keith Martin, "HRTF Measurements of a KEMAR Dummy-Head Microphone", MIT Media Lab Machine Listening Group, 1994. The data is Copyright 1994 by the MIT Media Laboratory and is provided free with no restrictions on use, provided the authors are cited.

To use a different HRIR, put a WAV with the same channel layout at `~/.config/keytrid/hrir-71.wav`.
