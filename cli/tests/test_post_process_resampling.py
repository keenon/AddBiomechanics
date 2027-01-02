import argparse
import os
from pathlib import Path
import tempfile
import unittest

import nimblephysics as nimble
import numpy as np

from addbiomechanics.commands.post_process import PostProcessCommand


class TestPostProcessResampling(unittest.TestCase):
    def check_samples(self, rate, expected, annotate=True, labels=True):
        bio = nimble.biomechanics
        model = Path(__file__).resolve().parents[2] / 'paper_data/Expert1/generic.osim'
        skel = bio.OpenSimParser.parseOsim(str(model)).skeleton
        header = bio.SubjectOnDiskHeader()
        header.setNumDofs(skel.getNumDofs())
        header.setNumJoints(skel.getNumJoints())
        processing = header.addProcessingPass()
        processing.setProcessingPassType(bio.ProcessingPassType.KINEMATICS)
        processing.setOpenSimFileText(model.read_text())
        trial = header.addTrial()
        trial.setName('synthetic')
        trial.setTimestep(0.01)
        markers = [{'M': np.array([i, 1., 1.])} for i in range(100)]
        trial.setMarkerObservations(markers if labels else [{} for _ in markers])
        reviewed = [i % 7 in (2, 3) for i in range(100)]
        reason = bio.MissingGRFReason
        reasons = [reason.manualReview if flag else reason.notMissingGRF for flag in reviewed]
        if labels:
            trial.setMissingGRFReason(reasons)
        if annotate and hasattr(trial, 'setHasManualGRFAnnotation'):
            trial.setHasManualGRFAnnotation(reviewed)
        trial_pass = trial.addPass()
        trial_pass.setType(bio.ProcessingPassType.KINEMATICS)
        poses = np.zeros((skel.getNumDofs(), 100))
        trial_pass.setPoses(poses)
        empty = np.zeros((0, 100))
        trial_pass.computeValues(skel, 0.01, poses, [], empty, empty, empty)

        parser = argparse.ArgumentParser()
        command = PostProcessCommand()
        command.register_subcommand(parser.add_subparsers(dest='command'))
        args = parser.parse_args(['post-process', 'in.b3d', 'out.b3d', '--sample-rate', str(rate)])
        with tempfile.TemporaryDirectory() as folder:
            # The command writes dropped_trials.txt in its working directory.
            previous = os.getcwd()
            try:
                os.chdir(folder)
                bio.SubjectOnDisk.writeB3D('in.b3d', header)
                self.assertTrue(command.run_local(args))
                output = bio.SubjectOnDisk('out.b3d')
                self.assertEqual(output.getTrialLength(0), len(expected))
                frames = output.readFrames(0, 0, len(expected))
                result = output.getHeaderProto().getTrials()[0]
                if labels:
                    self.assertEqual([dict(f.markerObservations)['M'][0] for f in frames], expected)
                    self.assertEqual([f.missingGRFReason for f in frames], [reasons[i] for i in expected])
                else:
                    self.assertTrue(all(not f.markerObservations for f in frames))
                    self.assertEqual(list(result.getMissingGRFReason()), [])
                if hasattr(result, 'getHasManualGRFAnnotation'):
                    flags = [reviewed[i] for i in expected] if annotate else []
                    self.assertEqual(list(result.getHasManualGRFAnnotation()), flags)
            finally:
                os.chdir(previous)

    def test_downsample_keeps_every_second_frame(self):
        self.check_samples(50, list(range(0, 100, 2)))

    def test_upsample_keeps_absent_annotations_and_holds_last_frame(self):
        self.check_samples(400, [min(round(i / 4), 99) for i in range(400)], annotate=False)

    def test_motion_only_trial_has_no_grf_labels(self):
        self.check_samples(50, list(range(0, 100, 2)), annotate=False, labels=False)
