from pathlib import Path


def test_functional_work_flow(testdir, tcp_port):
    server_path = Path(__file__).parent.joinpath("server.py").absolute()
    testdir.makepyfile(
        """
        import sys
        import socket
        from xprocess import ProcessStarter

        def test_server(request, xprocess):
            port = %r
            data = "spam\\n"
            server_path = %r

            class Starter(ProcessStarter):
                pattern = "started"
                max_read_lines = 200
                args = [sys.executable, server_path, port]

            # required so test won't hang on pytest_unconfigure
            xprocess.proc_wait_timeout = 1

            xprocess.ensure("server_workflow_test", Starter)

            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.connect(("localhost", port))
                sock.sendall(bytes(data, "utf-8"))
                received = str(sock.recv(1024), "utf-8")
                assert received == data.upper()
    """
        % (tcp_port, str(server_path))
    )
    result = testdir.runpytest()
    result.stdout.fnmatch_lines("*1 passed*")
    result = testdir.runpytest("--xshow")
    result.stdout.fnmatch_lines("*LIVE*")
    result = testdir.runpytest("--xkill")
    result.stdout.fnmatch_lines("*TERMINATED*")


def test_process_logs_on_failure(pytester):
    pytester.makeini("[pytest]")
    result = pytester.inline_runsource(
        r"""
        import sys

        import pytest

        from xprocess import ProcessStarter

        class Starter(ProcessStarter):
            pattern = "ready"
            args = [sys.executable, "-c", r"print('ready\nworker output')"]

        def test_passes(xprocess):
            xprocess.ensure("previous", Starter)

        @pytest.fixture
        def worker(xprocess):
            xprocess.ensure("worker", Starter)
            yield
            xprocess.ensure("cleanup", Starter)
            pytest.fail("teardown failed")

        def test_fails(worker):
            pytest.fail("test failed")
        """
    )
    result.assertoutcome(passed=1, failed=2)
    sections = [
        (report.when, title, content)
        for report in result.getreports("pytest_runtest_logreport")
        for title, content in report.sections
        if title.endswith(" log")
    ]
    assert sections == [
        ("call", "worker log", "worker output\n"),
        ("teardown", "cleanup log", "worker output\n"),
    ]
