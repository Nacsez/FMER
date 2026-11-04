# SPDX-License-Identifier: GPL-3.0-only
"""32 original character instruments for Expressions 3, 30 October 2026.

These are new six-operator designs, not renamed/micro-detuned copies or OEM
derivatives. The approved Expressions 2 instruments remain byte-for-byte stable.
Operator tuples are OP6..OP1; routing/envelope helpers document their meaning.
"""
from sound_collection_fm import _row, fixed


def recipes():
    rows = []
    def drum(name, title, algorithm, feedback, ratios, levels, shapes, description, **kw):
        rows.append(_row(name, title, 'Percussion', algorithm, feedback, ratios,
                         levels, shapes, description, category='Percussion', **kw))
    drum('GRAVITYK', 'Gravity folded kick', 17, 2,
         [2, 1, .5, 3, 1, .5], [64, 71, 70, 55, 74, 88],
         'click short kick click boom boom',
         'Low folding thud with a rapidly falling tap above a long half-ratio body.',
         note=36, pitch=[99, 87, 78, 88, 70, 50, 50, 50], tags=['kick', 'deep', 'elastic'])
    drum('PEBBLEK', 'Pebble tiny kick', 23, 1,
         [3, 1, 1, 2.19, 1, .5], [53, 72, 78, 57, 73, 77],
         'click short kick click short kick',
         'Small dry stone tap and close low body; deliberately short for fast patterns.',
         note=40, pitch=[99, 97, 83, 92, 62, 50, 50, 50], tags=['kick', 'tiny', 'tight'])
    drum('HULLKICK', 'Hull resonator kick', 9, 4,
         [1.41, 1, 2.67, .5, 4.13, 1], [78, 69, 74, 80, 73, 71],
         'click wood short boom chiff kick',
         'A hollow hull knock above a pitched low membrane; velocity reveals the metal edge.',
         note=36, pitch=[99, 91, 76, 88, 64, 50, 50, 50], tags=['kick', 'hollow', 'metal'])
    drum('COILSNARE', 'Coil spring snare', 15, 7,
         [fixed(3470), 1.73, fixed(1430), 1, 2.41, 1], [94, 80, 71, 77, 70, 73],
         'snare short snare short wood snare',
         'Wire spray around a springy mid body, with a little pitched rebound after the crack.',
         note=48, tags=['snare', 'spring', 'wire'])
    drum('FIZZSNARE', 'Fizz bottle snare', 2, 7,
         [fixed(6470), fixed(2190), 2.37, 1, fixed(1190), 1], [95, 83, 69, 72, 80, 75],
         'hat snare short snare short short',
         'Bright fizzy crack with a short low pop; high-pass trims rumble without thinning the body.',
         note=52, controls={145: 1, 162: 240}, tags=['snare', 'fizz', 'sharp'])
    drum('VELCRORIP', 'Velcro rip accent', 18, 7,
         [fixed(3170), fixed(1790), 1.43, fixed(4330), 2.71, 1], [91, 80, 79, 85, 85, 82],
         'chiff snare short snare short snare',
         'Dense tearing FM noise that opens into a short rough tail; a tactile electronic backbeat.',
         note=55, controls={145: 1, 162: 650}, tags=['snare', 'ripping', 'noise'])
    drum('BOLTCLAP', 'Bolt electric clap', 24, 7,
         [fixed(4110), fixed(1370), fixed(970), fixed(1810), fixed(2230), fixed(710)], [95, 65, 63, 61, 64, 64],
         'short short click snare snare short',
         'Staggered independent partial decays make an electric clap-like accent; no sampled flam.',
         note=60, tags=['clap', 'electric', 'crack'])
    drum('GRAINSHAKE', 'Grain pocket shaker', 10, 7,
         [fixed(5870), fixed(1730), fixed(2390), fixed(7210), fixed(3130), fixed(3790)], [94, 83, 72, 92, 77, 66],
         'hat short snare short hat snare',
         'Dry granular rattle with separated high particles and a soft low scrape.',
         note=60, controls={145: 1, 162: 1800}, tags=['shaker', 'grain', 'dry'])
    drum('TINFOIL', 'Tinfoil crinkle hat', 12, 7,
         [fixed(7190), fixed(2830), fixed(4790), fixed(6130), fixed(1810), fixed(3370)], [95, 81, 78, 68, 91, 64],
         'hat hat short hat short short',
         'A crumpled high-metal tick with a slightly longer low crinkle; opens up on accents.',
         note=60, controls={145: 1, 162: 2500}, tags=['hat', 'crinkle', 'short'])
    drum('GLASSHAT', 'Glass beads open hat', 27, 5,
         [7.31, 3.17, 5.13, 2.79, 4.37, 3.71], [86, 75, 66, 78, 70, 60],
         'short snare snare short snare snare',
         'Pitched inharmonic beads, deliberately less noisy than a foil hat and playable across the keyboard.',
         note=84, controls={145: 1, 162: 2300}, tags=['hat', 'glass', 'pitched'])
    drum('SLINKYTOM', 'Slinky rebound tom', 20, 3,
         [1.37, 1, 1, 3.13, 2.19, .5], [72, 71, 80, 73, 70, 72],
         'short wood boom click wood boom',
         'A long rubbery pitch fall around a deep tom; the brighter contact falls away first.',
         note=43, pitch=[99, 68, 65, 83, 73, 53, 50, 50], tags=['tom', 'rubber', 'sweep'])
    drum('KNUCKLE', 'Knuckle hollow wood', 28, 1,
         [2.73, 1, 3.91, 1.49, 2, 1], [68, 77, 70, 70, 64, 72],
         'click wood click short wood short',
         'Three hollow wooden modes with a compact front; a small tuned hand percussion voice.',
         note=62, tags=['wood', 'hand', 'hollow'])
    drum('GAMELAN', 'Gamelan struck bronze', 21, 4,
         [3.13, 1, 1.49, 4.37, 1, 2.03], [82, 72, 65, 80, 70, 61],
         'brightstrike ring ring hammer ring ring',
         'Unequal bronze modes drift against one another after a hard strike, with a restrained low gong.',
         note=55, tags=['gong', 'bronze', 'inharmonic'])
    drum('DRAINPIPE', 'Drainpipe resonant hit', 11, 6,
         [1.43, 2.17, 1, 4.71, 1.49, .5], [84, 77, 78, 75, 73, 69],
         'click wood boom short wood boom',
         'A pitched resonant pipe struck with a loose metallic rattle; dark enough to sit below snares.',
         note=43, tags=['pipe', 'resonant', 'low'])
    drum('LASERDROP', 'Laser elastic drop', 16, 4,
         [3, 1, 2, 1, 1, 1], [70, 73, 74, 75, 77, 84],
         'click short chiff wood wood boom',
         'A descending game-like laser with a rounded finish, distinct from a bass drum or siren.',
         note=60, pitch=[99, 61, 64, 84, 82, 55, 48, 50], tags=['zap', 'laser', 'sweep'])
    drum('TINCRASH', 'Tin sheet crash', 7, 7,
         [fixed(5330), fixed(1990), fixed(3730), fixed(2510), 5.31, 2.67], [94, 80, 80, 69, 88, 64],
         'snare ring ring ring short ring',
         'A thin struck sheet that unfurls into a gritty metallic tail without a large reverb.',
         note=60, controls={145: 1, 162: 1450}, tags=['crash', 'tin', 'grit'])

    def melodic(name, title, family, algorithm, feedback, ratios, levels, shapes, description, **kw):
        rows.append(_row(name, title, family, algorithm, feedback, ratios, levels,
                         shapes, description, **kw))
    melodic('FROGBEEP', 'Frog rubber arpeggio', 'Leads', 18, 4,
            [3, 1, 2, 1, 2, 1], [75, 69, 73, 77, 80, 85],
            'chiff brightpluck pluck short wah pluck',
            'A nasal croak bends into a hollow pluck; velocity controls how hard it bites.',
            tags=['arp', 'frog', 'rubber'], pitch=[99, 85, 70, 90, 56, 50, 50, 50])
    melodic('GLITCHPEAR', 'Glitch pearl pluck', 'Leads', 8, 3,
            [fixed(1730), 3, 2, 1, 5.03, 1], [61, 70, 73, 79, 70, 75],
            'click brightpluck pluck pluck short pluck',
            'A fixed-frequency chip ticks against a tuned pearl body, changing color across the keyboard.',
            tags=['arp', 'chip', 'glassy'])
    melodic('BUBBLEROPE', 'Bubble rope sequence', 'Leads', 19, 5,
            [2, 1, .5, 3, 1, 2], [79, 74, 64, 68, 74, 65],
            'wah pluck pluck chiff brightpluck pluck',
            'Throaty bubbles with a soft low octave and a quick bright strand on top.',
            tags=['arp', 'bubbles', 'hollow'])
    melodic('NEONMALLET', 'Neon neon-tube mallet', 'Keys', 26, 2,
            [3.01, 2.03, 1, 7, 2, 1], [74, 65, 78, 68, 68, 67],
            'brightstrike tine tine hammer pluck tine',
            'A glass mallet with beating sidebands and a short woody strike; suitable for precise ostinatos.',
            category='Mallets', tags=['arp', 'mallet', 'neon'])
    melodic('CRICKETARP', 'Cricket bent arpeggio', 'Leads', 13, 5,
            [7, 3, 2, 1, fixed(4310), 1], [82, 74, 70, 77, 55, 72],
            'chiff short brightpluck pluck click pluck',
            'A sharp insect chirp resolves to a tuned pluck; short notes emphasize the chirp.',
            note=72, tags=['arp', 'insect', 'bright'])
    melodic('BENTBELL', 'Bent bell cascade', 'Keys', 5, 2,
            [3.47, 1, 2.03, 2, 7.13, 1], [77, 73, 70, 68, 74, 69],
            'brightpluck ring hammer tine brightstrike ring',
            'Three different bell decays produce a lopsided cascade with a clear tuned center.',
            category='Bells', tags=['arp', 'bell', 'bent'])
    melodic('PIXELSEED', 'Pixel seed pluck', 'Leads', 1, 6,
            [5, 2, 1, 1, 3, 1], [83, 71, 72, 76, 76, 72],
            'short brightpluck pluck pluck brightpluck pluck',
            'A crunchy square-like digital seed with quick falling brightness and a solid middle.',
            tags=['arp', 'pixel', 'crunch'])
    melodic('WATERCLOCK', 'Water clock droplets', 'Keys', 29, 1,
            [1.5, 1, 2.01, 1, 4, 2], [69, 73, 73, 64, 71, 62],
            'brightpluck tine pluck wood hammer tine',
            'Soft watery partials and a tiny wooden tick; stays articulate in dense repeated figures.',
            category='Mallets', tags=['arp', 'water', 'soft'])

    melodic('MOTHVEIL', 'Moth veil shimmer', 'Pads', 14, 5,
            [fixed(1310), 3.01, 1, 1, 2.01, 1], [65, 67, 73, 73, 70, 72],
            'air shimmer moving swell bloom swell',
            'A quiet fixed-frequency wing shimmer crosses a slow, stable pad body.',
            controls={173: 22, 148: 3, 194: 63}, tags=['ambient', 'moth', 'shimmer'])
    melodic('WAXCHOIR', 'Wax vowel choir', 'Pads', 22, 3,
            [2, 1, 1, 3, 2, .5], [78, 70, 68, 68, 64, 66],
            'bloom swell bow moving swell swell',
            'Slowly changing odd/even harmonic bands give a melted vowel-like pad, without sampled voices.',
            detune=[7, 6, 8, 7, 9, 7], controls={169: 16, 173: 21}, tags=['ambient', 'vowel', 'warm'])
    melodic('JELLYTIDE', 'Jelly tide low drift', 'Pads', 17, 3,
            [1.01, 2, .5, 3, 1, 1], [63, 70, 68, 66, 78, 82],
            'moving bloom drone shimmer bloom swell',
            'A low soft swell with irregular harmonic growth and gentle delayed pitch movement.',
            note=48, lfo=[17, 52, 8, 9, 0, 2], controls={147: 1, 173: 23, 148: 3}, tags=['ambient', 'jelly', 'low'])
    melodic('LANTERN', 'Paper lantern glow', 'Pads', 30, 2,
            [3.01, 1, 2, 1.01, 2.01, .5], [66, 64, 66, 69, 61, 67],
            'air bow swell shimmer swell bow',
            'A glowing additive-leaning pad with weak detuned upper partials and a softly breathing front.',
            controls={173: 20, 148: 2}, tags=['ambient', 'lantern', 'gentle'])
    melodic('PLASMAWORM', 'Plasma worm motion', 'Experimental', 16, 6,
            [fixed(710), 1.37, 2.03, .5, 3.17, 1], [75, 72, 68, 74, 79, 82],
            'moving bloom shimmer drone moving bow',
            'A squishy inharmonic growl slowly reveals new sidebands; use sparse held notes.',
            note=48, lfo=[13, 30, 6, 12, 0, 2], controls={147: 1, 173: 17}, tags=['weird', 'plasma', 'growl'])
    melodic('ORBITMOSS', 'Orbit moss rhythm', 'Experimental', 20, 4,
            [2.01, 1, 1.5, fixed(2510), 1.01, .5], [78, 67, 64, 56, 70, 67],
            'moving drone bloom shimmer bow drone',
            'A mossy low body and a tiny metallic satellite with audible amplitude pulses.',
            note=48, lfo=[35, 34, 2, 30, 0, 1], controls={147: 1, 174: 19, 173: 21}, profiles=(0, 0), tags=['weird', 'pulse', 'moss'])
    melodic('SQUEAKWEB', 'Squeak web filaments', 'Experimental', 9, 5,
            [fixed(1930), 2.17, 1.01, 1, fixed(3170), 2], [72, 70, 66, 74, 64, 68],
            'chiff moving bloom soft shimmer soft',
            'A squeaky opening stretches into tangled fixed and tuned filaments as the note is held.',
            lfo=[27, 42, 5, 9, 1, 2], controls={147: 1, 173: 20}, tags=['weird', 'squeak', 'evolving'])
    melodic('FROSTWIRE', 'Frost wire suspension', 'Experimental', 25, 2,
            [5.01, 1, 1.01, 2.03, 3.97, .5], [74, 64, 65, 58, 56, 63],
            'shimmer swell bloom bow drone swell',
            'Suspended glass wires beat slowly above a soft dark foundation; leave long space between changes.',
            controls={169: 18, 173: 26, 148: 3, 194: 68}, profiles=(2, 0), tags=['weird', 'ice', 'suspended'])
    assert len(rows) == 32
    return rows
