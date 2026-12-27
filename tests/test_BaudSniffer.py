import io
import runpy
import unittest
from contextlib import redirect_stdout
from unittest.mock import MagicMock, patch

import serial

import BaudSniffer


class TestSerialSettings(unittest.TestCase):
    def test_stopbits(self):
        self.assertEqual(BaudSniffer.set_stopbit("1"), serial.STOPBITS_ONE)
        self.assertEqual(BaudSniffer.set_stopbit("2"), serial.STOPBITS_TWO)
        self.assertIsNone(BaudSniffer.set_stopbit("3"))

    def test_bytesizes(self):
        self.assertEqual(BaudSniffer.set_bytesize("8"), serial.EIGHTBITS)
        self.assertEqual(BaudSniffer.set_bytesize("7"), serial.SEVENBITS)
        self.assertEqual(BaudSniffer.set_bytesize("6"), serial.SIXBITS)
        self.assertEqual(BaudSniffer.set_bytesize("5"), serial.FIVEBITS)
        self.assertIsNone(BaudSniffer.set_bytesize("9"))

    def test_parities(self):
        self.assertEqual(BaudSniffer.set_parity("N"), serial.PARITY_NONE)
        self.assertEqual(BaudSniffer.set_parity("E"), serial.PARITY_EVEN)
        self.assertEqual(BaudSniffer.set_parity("O"), serial.PARITY_ODD)
        self.assertEqual(BaudSniffer.set_parity("M"), serial.PARITY_MARK)
        self.assertEqual(BaudSniffer.set_parity("S"), serial.PARITY_SPACE)
        self.assertIsNone(BaudSniffer.set_parity("Q"))

    def test_slice_parameter(self):
        self.assertEqual(
            BaudSniffer.slice_serialport_parameter("8N1"),
            ("8", "N", "1"),
        )
        with patch("builtins.print"):
            BaudSniffer.slice_serialport_parameter("8N15")
        with self.assertRaises(ValueError):
            BaudSniffer.slice_serialport_parameter("8N")


class TestPortOperations(unittest.TestCase):
    @patch("BaudSniffer.serial.Serial")
    def test_open_port_success(self, mock_serial):
        serial_instance = MagicMock()
        serial_instance.read.return_value = b"OK"
        serial_instance.__enter__.return_value = serial_instance
        mock_serial.return_value = serial_instance

        result = BaudSniffer.open_port(9600, "8", "N", "1")

        self.assertEqual(result, b"OK")
        serial_instance.read.assert_called_once_with(BaudSniffer.BYTE_SIZE_TO_READ)
        mock_serial.assert_called_once()

    @patch("BaudSniffer.serial.Serial")
    def test_open_port_serial_exception(self, mock_serial):
        mock_serial.side_effect = serial.SerialException("closed")

        result = BaudSniffer.open_port(9600, "8", "N", "1")

        self.assertEqual(result, b"Fail")

    def test_estimate_connection_quality(self):
        self.assertTrue(
            BaudSniffer.estimate_connection_quality("OK", b"OK"),
        )
        self.assertFalse(
            BaudSniffer.estimate_connection_quality("", b""),
        )
        self.assertFalse(
            BaudSniffer.estimate_connection_quality("Fail", b"Fail"),
        )
        self.assertFalse(
            BaudSniffer.estimate_connection_quality("A\n", b"A\n"),
        )
        self.assertFalse(
            BaudSniffer.estimate_connection_quality("A", b"B"),
        )

    @patch("BaudSniffer.display_text")
    @patch("BaudSniffer.open_port")
    @patch("BaudSniffer.estimate_connection_quality")
    def test_try_baudrate(
        self,
        mock_quality,
        mock_open_port,
        mock_display,
    ):
        BaudSniffer.connection_list.clear()
        mock_open_port.return_value = b"OK"
        mock_quality.side_effect = [True] + [False] * (
            len(BaudSniffer.baudrate_list) - 1
        )

        BaudSniffer.try_baudrate("8N1")

        self.assertEqual(
            BaudSniffer.connection_list,
            [("8N1", BaudSniffer.baudrate_list[0])],
        )
        self.assertEqual(
            mock_open_port.call_count,
            len(BaudSniffer.baudrate_list),
        )
        self.assertEqual(
            mock_display.call_count,
            len(BaudSniffer.baudrate_list),
        )


class TestOutputAndRuntime(unittest.TestCase):
    def setUp(self):
        BaudSniffer.connection_list.clear()

    def test_display_text(self):
        with redirect_stdout(io.StringIO()) as output:
            BaudSniffer.display_text(9600, "8N1", b"OK", "OK")

        text = output.getvalue()
        self.assertIn("8N1", text)
        self.assertIn("9600", text)
        self.assertIn("OK", text)

    def test_display_best_connection_empty(self):
        with redirect_stdout(io.StringIO()) as output:
            BaudSniffer.display_best_connection()
        self.assertIn("Found the following Settings", output.getvalue())
        self.assertNotIn("Best Connection", output.getvalue())

    def test_display_best_connection_populated(self):
        BaudSniffer.connection_list.extend([
            ("8N1", 9600),
            ("7E2", 115200),
        ])

        with redirect_stdout(io.StringIO()) as output:
            BaudSniffer.display_best_connection()

        text = output.getvalue()
        self.assertIn("115200bps", text)
        self.assertIn("8N1", text)
        self.assertIn("7E2", text)

    def test_stop_program(self):
        with patch("builtins.input", return_value="x") as mock_input:
            BaudSniffer.stop_program()
        mock_input.assert_called_once()

    def test_return_duration(self):
        result = BaudSniffer.return_duration()
        expected = round(
            len(BaudSniffer.baudrate_list)
            * len(BaudSniffer.serialport_settings_list)
            * BaudSniffer.TIMEOUT_SERIAL_PORT_SEC
            * 0.0166667,
            2,
        )
        self.assertEqual(result, expected)


class TestPlatformChecks(unittest.TestCase):
    @patch("BaudSniffer.stop_program")
    @patch("BaudSniffer.os.popen")
    @patch("BaudSniffer.platform.platform")
    def test_check_for_wsl_warning(
        self,
        mock_platform,
        mock_popen,
        mock_stop,
    ):
        mock_platform.return_value = "Linux-6"
        mock_popen.return_value.read.return_value = "Windows"

        BaudSniffer.check_for_wsl()

        mock_stop.assert_called_once()

    @patch("BaudSniffer.stop_program")
    @patch("BaudSniffer.os.popen")
    @patch("BaudSniffer.platform.platform")
    def test_check_for_wsl_no_warning_linux(
        self,
        mock_platform,
        mock_popen,
        mock_stop,
    ):
        mock_platform.return_value = "Linux-6"
        mock_popen.return_value.read.return_value = ""

        BaudSniffer.check_for_wsl()

        mock_stop.assert_not_called()

    @patch("BaudSniffer.stop_program")
    @patch("BaudSniffer.platform.platform")
    def test_check_for_wsl_no_warning_non_linux(
        self,
        mock_platform,
        mock_stop,
    ):
        mock_platform.return_value = "Windows-11"

        BaudSniffer.check_for_wsl()

        mock_stop.assert_not_called()

    @patch("BaudSniffer.stop_program")
    @patch("BaudSniffer.platform.platform")
    def test_check_for_windows_wrong_port(
        self,
        mock_platform,
        mock_stop,
    ):
        mock_platform.return_value = "Windows-11"
        with patch.object(BaudSniffer, "SETTING_SERIAL_PORT", "/dev/ttyUSB0"):
            BaudSniffer.check_for_windows()
        mock_stop.assert_called_once()

    @patch("BaudSniffer.stop_program")
    @patch("BaudSniffer.platform.platform")
    def test_check_for_windows_correct_port(
        self,
        mock_platform,
        mock_stop,
    ):
        mock_platform.return_value = "Windows-11"
        with patch.object(BaudSniffer, "SETTING_SERIAL_PORT", "COM4"):
            BaudSniffer.check_for_windows()
        mock_stop.assert_not_called()

    @patch("BaudSniffer.stop_program")
    @patch("BaudSniffer.platform.platform")
    def test_check_for_windows_on_linux(
        self,
        mock_platform,
        mock_stop,
    ):
        mock_platform.return_value = "Linux-6"
        BaudSniffer.check_for_windows()
        mock_stop.assert_not_called()

    @patch("BaudSniffer.stop_program")
    @patch("BaudSniffer.platform.platform")
    def test_check_for_linux_wrong_port(
        self,
        mock_platform,
        mock_stop,
    ):
        mock_platform.return_value = "Linux-6"
        with patch.object(BaudSniffer, "SETTING_SERIAL_PORT", "COM4"):
            BaudSniffer.check_for_linux()
        mock_stop.assert_called_once()

    @patch("BaudSniffer.stop_program")
    @patch("BaudSniffer.platform.platform")
    def test_check_for_linux_correct_port(
        self,
        mock_platform,
        mock_stop,
    ):
        mock_platform.return_value = "Linux-6"
        with patch.object(BaudSniffer, "SETTING_SERIAL_PORT", "/dev/ttyUSB0"):
            BaudSniffer.check_for_linux()
        mock_stop.assert_not_called()

    @patch("BaudSniffer.stop_program")
    @patch("BaudSniffer.platform.platform")
    def test_check_for_linux_on_windows(
        self,
        mock_platform,
        mock_stop,
    ):
        mock_platform.return_value = "Windows-11"
        BaudSniffer.check_for_linux()
        mock_stop.assert_not_called()


class TestMain(unittest.TestCase):
    @patch("BaudSniffer.display_best_connection")
    @patch("BaudSniffer.try_baudrate")
    @patch("BaudSniffer.check_for_linux")
    @patch("BaudSniffer.check_for_windows")
    @patch("BaudSniffer.check_for_wsl")
    @patch("BaudSniffer.time.time", side_effect=[100.0, 160.0])
    def test_main(
        self,
        mock_time,
        mock_wsl,
        mock_windows,
        mock_linux,
        mock_try,
        mock_display,
    ):
        with redirect_stdout(io.StringIO()) as output:
            BaudSniffer.main()

        self.assertIn("Used Serial Port", output.getvalue())
        self.assertIn("Runtime", output.getvalue())
        mock_wsl.assert_called_once()
        mock_windows.assert_called_once()
        mock_linux.assert_called_once()
        self.assertEqual(
            mock_try.call_count,
            len(BaudSniffer.serialport_settings_list),
        )
        mock_display.assert_called_once()

    @patch("BaudSniffer.serial.Serial")
    def test_module_entry_point(self, mock_serial):
        mock_serial.side_effect = serial.SerialException("closed")

        with redirect_stdout(io.StringIO()):
            runpy.run_module("BaudSniffer", run_name="__main__")


if __name__ == "__main__":
    unittest.main()
