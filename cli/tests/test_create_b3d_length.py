import argparse
import tempfile
import unittest
from pathlib import Path

import nimblephysics as nimble
import numpy as np

from addbiomechanics.commands.create_b3d import CreateB3DCommand


class CreateB3DLengthTests(unittest.TestCase):
    def setUp(self):
        self.command = CreateB3DCommand()
        self.parser = argparse.ArgumentParser()
        self.command.register_subcommand(self.parser.add_subparsers(dest='command'))
        self.model = Path(__file__).resolve().parents[2] / 'paper_data' / 'Expert1' / 'generic.osim'

    def convert(self, length, expected, *options):
        with tempfile.TemporaryDirectory() as tmp:
            motion = Path(tmp) / 'input.mot'
            override = Path(tmp) / 'override.csv'
            output = Path(tmp) / 'output.b3d'
            parser = nimble.biomechanics.OpenSimParser
            skeleton = parser.parseOsim(str(self.model)).skeleton
            poses = np.zeros((skeleton.getNumDofs(), length))
            parser.saveMot(skeleton, str(motion), (np.arange(length) / 100).tolist(), poses)
            # Only the frames beyond the old limit contain a translation.
            override.write_text('ground_pelvis_pos_3\n' + '0\n' * min(length, 5000)
                                + '1\n' * max(0, length - 5000))
            args = self.parser.parse_args([
                'create-b3d', str(output), '--opensim-path', str(self.model),
                '--poses-mot-path', str(motion), '--joint-poses-csv-path', str(override),
                *options,
            ])
            self.assertTrue(self.command.run_local(args))
            subject = nimble.biomechanics.SubjectOnDisk(str(output))
            self.assertEqual(subject.getTrialLength(0), expected)
            self.assertAlmostEqual(subject.getTrialTimestep(0), 0.01)
            last = subject.readFrames(0, expected - 1, 1)[0].processingPasses[0]
            self.assertAlmostEqual(last.pos[3], float(expected > 5000), places=5)

    def test_full_motion_by_default(self):
        self.convert(5100, 5100)

    def test_explicit_limit_before_filtering(self):
        self.convert(5100, 5000, '--max-frames', '5000')

    def test_limit_does_not_extend_shorter_input(self):
        self.convert(50, 50, '--max-frames', '100')

    def test_limit_must_allow_filter_padding(self):
        for limit in ('-1', '0', '12'):
            with self.subTest(limit=limit), self.assertRaises(SystemExit):
                self.parser.parse_args([
                    'create-b3d', 'output.b3d', '--opensim-path', str(self.model),
                    '--poses-mot-path', 'input.mot', '--max-frames', limit,
                ])
