import argparse
import tempfile
import unittest
from pathlib import Path

import nimblephysics as nimble

from addbiomechanics.commands.create_b3d import CreateB3DCommand


class CreateB3DTests(unittest.TestCase):
    def setUp(self):
        self.command = CreateB3DCommand()
        self.parser = argparse.ArgumentParser()
        self.command.register_subcommand(self.parser.add_subparsers(dest='command'))

    def test_create_from_mot_without_csv_override(self):
        self.check_conversion(use_override=False)

    def test_create_with_csv_override(self):
        self.check_conversion(use_override=True)

    def check_conversion(self, use_override):
        fixtures = Path(__file__).resolve().parents[2] / 'paper_data' / 'Expert1'
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'walking.b3d'
            options = []
            if use_override:
                csv = Path(tmp) / 'override.csv'
                csv.write_text('ground_pelvis_pos_0\n' + '0.2\n' * 143)
                options = ['--joint-poses-csv-path', str(csv)]
            args = self.parser.parse_args([
                'create-b3d', str(output),
                '--opensim-path', str(fixtures / 'generic.osim'),
                '--poses-mot-path', str(fixtures / 'walking1.mot'),
            ] + options)
            self.assertTrue(self.command.run_local(args))
            self.assertTrue(output.is_file())
            subject = nimble.biomechanics.SubjectOnDisk(str(output))
            self.assertEqual(subject.getNumTrials(), 1)
            self.assertEqual(subject.getTrialLength(0), 143)
            if use_override:
                frame = subject.readFrames(0, 0, 1)[0]
                self.assertAlmostEqual(frame.processingPasses[0].pos[0], 0.2, places=5)

    def test_cli_requires_both_model_and_motion(self):
        for flag in ['--opensim-path', '--poses-mot-path']:
            with self.subTest(flag=flag):
                with self.assertRaises(SystemExit):
                    self.parser.parse_args(['create-b3d', 'output.b3d', flag, 'input'])
