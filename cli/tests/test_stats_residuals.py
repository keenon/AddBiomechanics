import argparse
import contextlib
import io
import unittest
from unittest.mock import Mock, patch

import nimblephysics as nimble

from addbiomechanics.commands.stats import StatsCommand


class ResidualStatsTests(unittest.TestCase):
    def stats(self, reasons, linear, angular):
        subject = Mock()
        subject.getTrialName.return_value = 'walk'
        subject.getNumTrials.return_value = 1
        subject.getTrialNumProcessingPasses.return_value = 1
        subject.getMissingGRF.return_value = reasons
        subject.getTrialMarkerRMSs.return_value = [0.01]
        subject.getTrialMarkerMaxs.return_value = [0.02]
        subject.getTrialLinearResidualNorms.return_value = linear
        subject.getTrialAngularResidualNorms.return_value = angular
        output = io.StringIO()
        args = argparse.Namespace(command='stats', file_path='test.b3d')
        with patch.object(nimble.biomechanics, 'SubjectOnDisk', return_value=subject):
            with contextlib.redirect_stdout(output):
                StatsCommand().run_local(args)
        return output.getvalue()

    def test_measured_zero_counts_but_missing_frame_does_not(self):
        reason = nimble.biomechanics.MissingGRFReason
        linear = [0., 2., 100.]
        angular = [8., 0., 300.]
        report = self.stats([reason.notMissingGRF, reason.notMissingGRF, reason.manualReview],
                            linear, angular)
        self.assertIn('Linear Residual (on frames with GRF): 1.0\n', report)
        self.assertIn('Angular Residual (on frames with GRF): 4.0\n', report)
        self.assertEqual(linear, [0., 2., 100.])
        self.assertEqual(angular, [8., 0., 300.])

    def test_all_measured_values_are_zero(self):
        report = self.stats([nimble.biomechanics.MissingGRFReason.notMissingGRF], [0.], [0.])
        self.assertEqual(report.count('Residual (on frames with GRF): 0.0\n'), 2)

    def test_all_frames_missing(self):
        report = self.stats([nimble.biomechanics.MissingGRFReason.manualReview], [100.], [200.])
        self.assertNotIn('Residual (on frames with GRF)', report)
