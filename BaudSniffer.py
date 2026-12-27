import os
import platform
import time

import serial
import serial.serialutil


## Constants
### For Linux: /dev/ttyS1 etc. ; For Windows: COM1 etc.
SETTING_SERIAL_PORT = 'COM4'  # Need to be adjusted for your system
TIMEOUT_SERIAL_PORT_SEC = 10
BYTE_SIZE_TO_READ = 10

connection_list: list[tuple[str, int]] = []

baudrate_list: list[int] = [
    110,
    300,
    600,
    1200,
    1800,
    2400,
    4800,
    9600,
    14400,
    19200,
    38400,
    57600,
    115200,
    128000,
    256000,
]

serialport_settings_list: list[str] = [
    '8N1',
    '8N2',
    '8E1',
    '8E2',
    '8O1',
    '8O2',
    '7N1',
    '7N2',
    '7E1',
    '7E2',
    '7O1',
    '7O2',
]


def open_port(
    baud_set: int,
    bytesize_set: str,
    parity_set: str,
    stopbit_set: str,
) -> bytes:
    new_bytesize_set = set_bytesize(bytesize_set)
    new_parity_set = set_parity(parity_set)
    new_stopbit_set = set_stopbit(stopbit_set)

    try:
        with serial.Serial(
            SETTING_SERIAL_PORT,
            baud_set,
            bytesize=new_bytesize_set,
            parity=new_parity_set,
            stopbits=new_stopbit_set,
            timeout=TIMEOUT_SERIAL_PORT_SEC,
        ) as ser:
            return ser.read(BYTE_SIZE_TO_READ)
    except serial.serialutil.SerialException:
        print("serial.serialutil.SerialException raised\n")
        return b'Fail'


def set_stopbit(stop_bit: str) -> float | None:
    if stop_bit == "1":
        return serial.STOPBITS_ONE
    if stop_bit == "2":
        return serial.STOPBITS_TWO
    print('Unsupported Stopbit (no Option)')
    return None


def set_bytesize(byte_size: str) -> int | None:
    if byte_size == "8":
        return serial.EIGHTBITS
    if byte_size == "7":
        return serial.SEVENBITS
    if byte_size == "6":
        return serial.SIXBITS
    if byte_size == "5":
        return serial.FIVEBITS
    print('Unsupported Byte Size (no Option):')
    return None


def set_parity(parity: str) -> str | None:
    if parity == "N":
        return serial.PARITY_NONE
    if parity == "E":
        return serial.PARITY_EVEN
    if parity == "O":
        return serial.PARITY_ODD
    if parity == "M":
        return serial.PARITY_MARK
    if parity == "S":
        return serial.PARITY_SPACE
    print('Unsupported Parity (no Option):', parity)
    return None


def try_baudrate(serialport_parameter: str) -> None:
    new_serialport_parameter = slice_serialport_parameter(serialport_parameter)
    for baudrate in baudrate_list:
        serialdata = open_port(
            baudrate,
            new_serialport_parameter[0],
            new_serialport_parameter[1],
            new_serialport_parameter[2],
        )
        bytes_in_text = serialdata.decode(encoding='UTF-8', errors='ignore')
        display_text(baudrate, serialport_parameter, serialdata, bytes_in_text)
        valid_connection_option = estimate_connection_quality(
            bytes_in_text,
            serialdata,
        )
        if valid_connection_option:
            connection_list.append((serialport_parameter, baudrate))


def slice_serialport_parameter(
    serialport_parameter_string: str,
) -> tuple[str, str, str]:
    if len(serialport_parameter_string) > 3:
        print('Parameter too long:', serialport_parameter_string)
    if len(serialport_parameter_string) < 3:
        raise ValueError(
            f'Invalid serial port parameter: {serialport_parameter_string}',
        )

    return (
        serialport_parameter_string[0],
        serialport_parameter_string[1],
        serialport_parameter_string[2],
    )

##
# This functions trys to perform the same task as a human would do when each 
# connection would be checked manual. Screen, Minicom etc. would present the 
# data as UTF-8 encoded and this function use this property to check for the 
# following criteria:
#
# "text.encode() == serialData" checks if serial data bytes and UTF-8 encoded 
#  text are the same
# "(not text)" returns True for empty text, and needs be False in this 
#  application aka text is not empty
# "text.isprintable()" returns False for special characters
#
# If all the points above are fulfilled the serial properties like 
# baudrate etc. should be correct. 
##
def estimate_connection_quality(text: str, serialdata: bytes) -> bool:
    if (
        text.encode() == serialdata
        and bool(text)
        and text.isprintable()
        and text != "Fail"
    ):
        print('\n########### Connection probably ok #############\n')
        return True
    return False


def display_text(
    actual_baud: int,
    actual_serialport_parameter: str,
    serial_data: bytes,
    text: str,
) -> None:
    print(
        "Parameter: ",
        actual_serialport_parameter,
        " | Baud:",
        actual_baud,
        " bps",
    )
    print("\n")
    print("Text (UTF-8):\t", text)
    print("Serial Data:\t", serial_data)
    print("\n")


def display_best_connection() -> None:
    connection_list.sort()
    print("\n\t Found the following Settings:\n")
    print("\n\t Serial Settings \t Baudrate\n")
    for serial_setting, baudrate in connection_list:
        print("\t", serial_setting, "\t\t\t\t", baudrate, "bps")

    if connection_list:
        best_setting, best_baudrate = max(
            connection_list,
            key=lambda connection: connection[1],
        )
        print(
            "\n\n\tBest Connection:",
            f"{best_setting} {best_baudrate}bps",
        )


def stop_program() -> None:
    input("\nPress any key to exit ...\n")


def return_duration() -> float:
    estimated_time_in_min = (
        len(baudrate_list)
        * len(serialport_settings_list)
        * TIMEOUT_SERIAL_PORT_SEC
    ) * 0.0166667
    return round(estimated_time_in_min, 2)

##
#
# Checks if a Windows C drive is a avaidable under Linux and 
# rise warning for WSL (Windows-Subsystem for Linux)
#
##
def check_for_wsl() -> None:
    if 'Linux' in platform.platform():
        test = os.popen('ls /mnt/c').read()
        if 'Windows' in test:
            print("\n\n\n\t\tAttention: \n")
            print(
                "\t\tIf you try to run the tool on WSL "
                "(Windows-Subsystem for Linux) please adjust the COM Port "
                "Parameter and use Windows.",
            )
            print("\t\tThe script will fail at the moment for this constellation.")
            stop_program()
 
##
#
# Checks for the correct serial port under Windows
#
##
def check_for_windows() -> None:
    if 'Windows' in platform.platform() and 'COM' not in SETTING_SERIAL_PORT:
        print("\n\n\t\tPlease adjust the COM Port for Windows.")
        stop_program()

##
#
# Checks for the correct serial port under Linux
#
##
def check_for_linux() -> None:
    if 'Linux' in platform.platform() and 'COM' in SETTING_SERIAL_PORT:
        print("\n\n\t\tPlease adjust the COM Port for Linux.")
        stop_program()
        
def main() -> None:
    script_start_time = time.time()
    check_for_wsl()
    check_for_windows()
    check_for_linux()
    print("\nUsed Serial Port: \n", SETTING_SERIAL_PORT, "\n")
    print("Estimated Time: ", return_duration(), "min\n")
    for serial_setting in serialport_settings_list:
        try_baudrate(serial_setting)
    display_best_connection()
    script_end_time = time.time()
    print(
        "\nRuntime: ",
        round((script_end_time - script_start_time) * 0.0166667, 2),
        " min",
    )


if __name__ == "__main__":
    main()