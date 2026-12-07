"""Installer controller contracts, with no real installation or account access."""
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QProcess, Signal
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication

import installer_app


class FakeProcess(QObject):
    finished = Signal(int, object)
    errorOccurred = Signal(object)
    ExitStatus = QProcess.ExitStatus
    ProcessError = QProcess.ProcessError
    jobs = []

    def start(self, program, arguments):
        self.program, self.arguments = program, arguments
        self.jobs.append(self)


class InstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        base = Path(self.directory.name)
        self.model = installer_app.InstallerController(resources=base, install_dir=base/'install', log_dir=base/'logs')
        for path in (self.model.binary, self.model.engine, self.model.payload/'python3.dll'):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'test fixture')
        FakeProcess.jobs = []
        self.replacement = patch.object(installer_app,'QProcess',FakeProcess)
        self.replacement.start()
        self.addCleanup(self.replacement.stop)
        self.addCleanup(self.dispose_qobjects)

    def dispose_qobjects(self):
        # Finish the fake process/controller lifecycle in this test. Otherwise
        # deleteLater is first delivered inside an unrelated tray test's qWait.
        self.model.poll.stop()
        for process in self.model.findChildren(FakeProcess):
            process.finished.disconnect()
            process.errorOccurred.disconnect()
        FakeProcess.jobs.clear()
        self.model.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def installed(self):
        target = Path(self.model.installDir)/'Verso.exe'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b'test fixture')

    def test_busy_close_is_blocked_and_only_one_job_starts(self):
        closed = QSignalSpy(self.model.requestWindowClose)
        self.model.startInstallation(); self.model.startInstallation(); self.model.requestClose()
        self.assertEqual(self.model.phase,'installing')
        self.assertFalse(self.model.canClose)
        self.assertEqual(len(FakeProcess.jobs),1)
        self.assertEqual(closed.count(),0)
        args = FakeProcess.jobs[0].arguments
        self.assertIn('/VERYSILENT',args)
        self.assertIn('/PAYLOADDIR='+str(self.model.payload),args)
        self.assertTrue(any(arg.startswith('/PROGRESSFILE=') for arg in args))

    def test_progress_is_real_monotonic_and_success_requires_exit_and_exe(self):
        self.model.startInstallation()
        self.model.progress_file.write_text(json.dumps({'progress':.42}))
        self.model._read_progress(); self.assertEqual(self.model.progress,.42)
        for text in ('{','{"progress":0.1}','{"progress":NaN}','{"progress":-1}'):
            self.model.progress_file.write_text(text)
            self.model._read_progress(); self.assertEqual(self.model.progress,.42)
        self.model.progress_file.write_text('{"progress":1}')
        self.model._read_progress(); self.assertLess(self.model.progress,1)
        self.installed()
        FakeProcess.jobs[-1].finished.emit(0,QProcess.ExitStatus.NormalExit)
        self.assertEqual((self.model.phase,self.model.progress),('success',1))
        self.assertTrue(self.model.canClose)

    def test_failure_retry_and_old_completion_do_not_replace_current_job(self):
        self.model.startInstallation(); old = FakeProcess.jobs[-1]
        old.errorOccurred.emit(QProcess.ProcessError.FailedToStart)
        self.assertEqual(self.model.phase,'error')
        self.assertTrue(self.model.canClose)
        self.model.retry(); self.assertEqual(self.model.phase,'installing')
        self.installed();old.finished.emit(0,QProcess.ExitStatus.NormalExit)
        self.assertEqual(self.model.phase,'installing')
        FakeProcess.jobs[-1].finished.emit(5,QProcess.ExitStatus.NormalExit)
        self.assertEqual(self.model.phase,'error')

    def test_missing_runtime_is_reported_without_launching_any_process(self):
        self.model.engine.unlink()
        self.model.startInstallation()
        self.assertEqual(self.model.phase,'error')
        self.assertEqual(FakeProcess.jobs,[])

    def test_failed_detached_launch_is_not_treated_as_success(self):
        self.replacement.stop()
        self.installed();self.model._phase='success'
        closed = QSignalSpy(self.model.requestWindowClose)
        with patch.object(QProcess,'startDetached',return_value=(False,0)):
            self.model.launchApp()
        self.assertEqual(self.model.phase,'error')
        self.assertEqual(closed.count(),0)

    def test_silent_arguments_and_engine_exit_code_are_forwarded(self):
        self.replacement.stop()
        arguments=['setup.exe','/VERYSILENT','/DIR=C:\\Test Folder','/TASKS=','/LOG=C:\\install.log']
        with patch.object(installer_app,'InstallerController',return_value=self.model), \
             patch.object(installer_app.sys,'argv',arguments), \
             patch('subprocess.run',return_value=SimpleNamespace(returncode=7)) as invoke:
            self.assertEqual(installer_app.main(),7)
        command=invoke.call_args.args[0]
        self.assertIn('/DIR=C:\\Test Folder',command)
        self.assertIn('/TASKS=',command)
        self.assertTrue(any(arg.startswith('/PROGRESSFILE=') for arg in command))


if __name__=='__main__':unittest.main()
