#!/usr/bin/env python3
"""
Anesthetic Gas Sensor Log Parser
Parses hex log data from the Phasein (Masimo) compatible gas sensor
"""

import sys
from enum import Enum
from dataclasses import dataclass
from typing import Optional, List


class SensorMode(Enum):
    SELF_TEST = 0
    SLEEP = 1
    MEASUREMENT = 2
    DEMO = 3


class AgentID(Enum):
    NO_AGENT = 0
    HALOTHANE = 1
    ENFLURANE = 2
    ISOFLURANE = 3
    SEVOFLURANE = 4
    DESFLURANE = 5


@dataclass
class StatusSummary:
    """Status summary byte (STS) interpretation"""
    bdet: bool          # Bit 0: Breath detected
    apnea: bool         # Bit 1: Apnea detected
    o2_low: bool        # Bit 2: O2 sensor low sensitivity
    o2_repl: bool       # Bit 3: Replace O2 sensor
    chk_adapt: bool     # Bit 4: Check adapter
    unspec_acc: bool    # Bit 5: Accuracy out of range
    sens_err: bool      # Bit 6: Sensor error
    o2_calib: bool      # Bit 7: O2 calibration required

    def __str__(self):
        flags = []
        if self.bdet:
            flags.append("BREATH_DETECTED")
        if self.apnea:
            flags.append("APNEA")
        if self.o2_low:
            flags.append("O2_LOW")
        if self.o2_repl:
            flags.append("REPLACE_O2_SENSOR")
        if self.chk_adapt:
            flags.append("CHECK_ADAPTER")
        if self.unspec_acc:
            flags.append("ACCURACY_OUT_OF_RANGE")
        if self.sens_err:
            flags.append("SENSOR_ERROR")
        if self.o2_calib:
            flags.append("O2_CALIBRATION_REQUIRED")
        return ", ".join(flags) if flags else "OK"


@dataclass
class WaveformData:
    """Waveform data: 5 words (10 bytes)"""
    co2: float      # Concentration * 100
    n2o: float
    aa1: float
    aa2: float
    o2: float

    def __str__(self):
        return f"CO2={self.co2:.2f}%, N2O={self.n2o:.2f}%, AA1={self.aa1:.2f}%, AA2={self.aa2:.2f}%, O2={self.o2:.2f}%"


@dataclass
class InspVals:
    """ID 0x00: Inspiration values"""
    co2: Optional[float]
    n2o: Optional[float]
    ax1: Optional[float]
    ax2: Optional[float]
    o2: Optional[float]

    def __str__(self):
        return f"CO2_insp={self._format(self.co2)}, N2O_insp={self._format(self.n2o)}, AX1_insp={self._format(self.ax1)}, AX2_insp={self._format(self.ax2)}, O2_insp={self._format(self.o2)}"

    @staticmethod
    def _format(val):
        return f"{val}%" if val is not None else "N/A"


@dataclass
class ExpVals:
    """ID 0x01: Expiration values"""
    co2: Optional[float]
    n2o: Optional[float]
    ax1: Optional[float]
    ax2: Optional[float]
    o2: Optional[float]

    def __str__(self):
        return f"CO2_exp={self._format(self.co2)}, N2O_exp={self._format(self.n2o)}, AX1_exp={self._format(self.ax1)}, AX2_exp={self._format(self.ax2)}, O2_exp={self._format(self.o2)}"

    @staticmethod
    def _format(val):
        return f"{val}%" if val is not None else "N/A"


@dataclass
class MomVals:
    """ID 0x02: Momentary values"""
    co2: Optional[float]
    n2o: Optional[float]
    ax1: Optional[float]
    ax2: Optional[float]
    o2: Optional[float]

    def __str__(self):
        return f"CO2_mom={self._format(self.co2)}, N2O_mom={self._format(self.n2o)}, AX1_mom={self._format(self.ax1)}, AX2_mom={self._format(self.ax2)}, O2_mom={self._format(self.o2)}"

    @staticmethod
    def _format(val):
        return f"{val}%" if val is not None else "N/A"


@dataclass
class GenVals:
    """ID 0x03: General values"""
    resp_rate: Optional[int]
    time_since_breath: Optional[int]
    primary_agent: Optional[AgentID]
    secondary_agent: Optional[AgentID]
    atm_pressure: Optional[float]

    def __str__(self):
        resp = f"{self.resp_rate}bpm" if self.resp_rate is not None else "N/A"
        time_br = f"{self.time_since_breath}s" if self.time_since_breath is not None else "N/A"
        primary = self.primary_agent.name if self.primary_agent else "N/A"
        secondary = self.secondary_agent.name if self.secondary_agent else "N/A"
        pressure = f"{self.atm_pressure}kPa" if self.atm_pressure is not None else "N/A"
        return f"RespRate={resp}, TimeSinceBrth={time_br}, PrimaryAgent={primary}, SecondaryAgent={secondary}, AtmPressure={pressure}"


@dataclass
class SensorModeReg:
    """Sensor mode register (ID 0x04, byte 0)"""
    mode: SensorMode

    def __str__(self):
        return f"Mode={self.mode.name}"


@dataclass
class SensorErrorReg:
    """Sensor error register (ID 0x04, byte 2)"""
    sw_err: bool
    hw_err: bool
    mfail: bool
    uncal: bool

    def __str__(self):
        flags = []
        if self.sw_err:
            flags.append("SW_ERR")
        if self.hw_err:
            flags.append("HW_ERR")
        if self.mfail:
            flags.append("MOTOR_FAIL")
        if self.uncal:
            flags.append("UNCALIBRATED")
        return ", ".join(flags) if flags else "OK"


@dataclass
class AdapterStatusReg:
    """Adapter status register (ID 0x04, byte 3)"""
    repl_adapt: bool
    no_adapt: bool
    o2_clogged: bool

    def __str__(self):
        flags = []
        if self.repl_adapt:
            flags.append("REPLACE_ADAPTER")
        if self.no_adapt:
            flags.append("NO_ADAPTER")
        if self.o2_clogged:
            flags.append("O2_CLOGGED")
        return ", ".join(flags) if flags else "OK"


@dataclass
class DataValidReg:
    """Data valid register (ID 0x04, byte 4)"""
    co2_or: bool
    n2o_or: bool
    ax_or: bool
    o2_or: bool
    temp_or: bool
    press_or: bool
    zero_req: bool

    def __str__(self):
        flags = []
        if self.co2_or:
            flags.append("CO2_OUT_OF_RANGE")
        if self.n2o_or:
            flags.append("N2O_OUT_OF_RANGE")
        if self.ax_or:
            flags.append("AGENT_OUT_OF_RANGE")
        if self.o2_or:
            flags.append("O2_OUT_OF_RANGE")
        if self.temp_or:
            flags.append("TEMP_OUT_OF_RANGE")
        if self.press_or:
            flags.append("PRESSURE_OUT_OF_RANGE")
        if self.zero_req:
            flags.append("ZERO_CALIBRATION_REQUIRED")
        return ", ".join(flags) if flags else "OK"


@dataclass
class SensorRegs:
    """ID 0x04: Sensor registers"""
    mode: SensorModeReg
    error: SensorErrorReg
    adapter: AdapterStatusReg
    data_valid: DataValidReg

    def __str__(self):
        return f"SensorMode={self.mode}, SensorError={self.error}, AdapterStatus={self.adapter}, DataValid={self.data_valid}"


@dataclass
class ConfigData:
    """ID 0x05: Configuration data"""
    o2_fitted: bool
    co2_fitted: bool
    n2o_fitted: bool
    hal_fitted: bool
    enf_fitted: bool
    iso_fitted: bool
    sev_fitted: bool
    des_fitted: bool
    hw_rev: int
    sw_rev_hi: int
    sw_rev_lo: int
    id_cfg: bool
    comm_proto_rev: int

    def __str__(self):
        fitted = []
        if self.o2_fitted:
            fitted.append("O2")
        if self.co2_fitted:
            fitted.append("CO2")
        if self.n2o_fitted:
            fitted.append("N2O")
        if self.hal_fitted:
            fitted.append("HAL")
        if self.enf_fitted:
            fitted.append("ENF")
        if self.iso_fitted:
            fitted.append("ISO")
        if self.sev_fitted:
            fitted.append("SEV")
        if self.des_fitted:
            fitted.append("DES")
        return f"Fitted={','.join(fitted)}, HWRev=0x{self.hw_rev:04X}, SWRev=0x{self.sw_rev_hi:02X}{self.sw_rev_lo:02X}, IDCfg={self.id_cfg}, CommProtoRev={self.comm_proto_rev}"


@dataclass
class ServiceData:
    """ID 0x06: Service data"""
    serial_num: int
    zero_disab: bool
    zero_in_progress: bool
    span_err: bool
    span_calib_in_progress: bool

    def __str__(self):
        return f"S/N=0x{self.serial_num:04X}, ZeroDisab={self.zero_disab}, ZeroInProgress={self.zero_in_progress}, SpanErr={self.span_err}, SpanCalibInProgress={self.span_calib_in_progress}"


@dataclass
class DataFrame:
    """Complete gas sensor data frame"""
    frame_id: int
    status: StatusSummary
    waveform: WaveformData
    slow_data: Optional[object]  # Various types depending on ID

    def __str__(self):
        return f"FrameID={self.frame_id} Status={self.status}\n  Waveform: {self.waveform}\n  SlowData: {self.slow_data}"


class GasSensorParser:
    """Parse and interpret anesthetic gas sensor data frames"""

    FRAME_SIZE = 21
    FLAG1 = 0xAA
    FLAG2 = 0x55

    def parse_hex_line(self, hex_line: str) -> Optional[DataFrame]:
        """Parse a single hex line from the log file"""
        try:
            # Parse hex string
            bytes_list = [int(b, 16) for b in hex_line.split()]
            
            if len(bytes_list) != self.FRAME_SIZE:
                print(f"ERROR: Invalid frame size {len(bytes_list)}, expected {self.FRAME_SIZE}")
                return None

            # Validate frame flags
            if bytes_list[0] != self.FLAG1 or bytes_list[1] != self.FLAG2:
                print(f"ERROR: Invalid frame flags 0x{bytes_list[0]:02X} 0x{bytes_list[1]:02X}")
                return None

            # Extract fields
            frame_id = bytes_list[2]
            status_byte = bytes_list[3]
            waveform_bytes = bytes_list[4:14]
            slow_data_bytes = bytes_list[14:20]
            checksum = bytes_list[20]

            # Verify checksum
            if not self._verify_checksum(bytes_list):
                print(f"WARNING: Checksum mismatch for frame {frame_id}")

            # Parse status byte
            status = self._parse_status(status_byte)

            # Parse waveform data
            waveform = self._parse_waveform(waveform_bytes)

            # Parse slow data based on frame ID
            slow_data = self._parse_slow_data(frame_id, slow_data_bytes)

            return DataFrame(frame_id, status, waveform, slow_data)

        except Exception as e:
            print(f"ERROR parsing line: {e}")
            return None

    def _verify_checksum(self, frame: List[int]) -> bool:
        """Verify frame checksum"""
        # Sum all bytes except FLAG1, FLAG2, and CHK
        checksum_calc = sum(frame[2:20]) & 0xFF
        checksum_calc = (~checksum_calc + 1) & 0xFF
        return checksum_calc == frame[20]

    def _parse_status(self, status_byte: int) -> StatusSummary:
        """Parse status summary byte"""
        return StatusSummary(
            bdet=(status_byte & 0x01) != 0,
            apnea=(status_byte & 0x02) != 0,
            o2_low=(status_byte & 0x04) != 0,
            o2_repl=(status_byte & 0x08) != 0,
            chk_adapt=(status_byte & 0x10) != 0,
            unspec_acc=(status_byte & 0x20) != 0,
            sens_err=(status_byte & 0x40) != 0,
            o2_calib=(status_byte & 0x80) != 0
        )

    def _parse_waveform(self, waveform_bytes: List[int]) -> WaveformData:
        """Parse 5 words (10 bytes) of waveform data"""
        co2 = (waveform_bytes[0] << 8 | waveform_bytes[1]) / 100.0
        n2o = (waveform_bytes[2] << 8 | waveform_bytes[3]) / 100.0
        aa1 = (waveform_bytes[4] << 8 | waveform_bytes[5]) / 100.0
        aa2 = (waveform_bytes[6] << 8 | waveform_bytes[7]) / 100.0
        o2 = (waveform_bytes[8] << 8 | waveform_bytes[9]) / 100.0

        return WaveformData(co2, n2o, aa1, aa2, o2)

    def _parse_slow_data(self, frame_id: int, slow_data: List[int]) -> Optional[object]:
        """Parse slow data based on frame ID"""
        if frame_id == 0x00:
            return self._parse_insp_vals(slow_data)
        elif frame_id == 0x01:
            return self._parse_exp_vals(slow_data)
        elif frame_id == 0x02:
            return self._parse_mom_vals(slow_data)
        elif frame_id == 0x03:
            return self._parse_gen_vals(slow_data)
        elif frame_id == 0x04:
            return self._parse_sensor_regs(slow_data)
        elif frame_id == 0x05:
            return self._parse_config_data(slow_data)
        elif frame_id == 0x06:
            return self._parse_service_data(slow_data)
        else:
            return None

    def _parse_insp_vals(self, data: List[int]) -> InspVals:
        """Parse inspiration values (ID 0x00)"""
        return InspVals(
            co2=self._parse_conc(data[0]),
            n2o=self._parse_conc(data[1]),
            ax1=self._parse_conc(data[2]),
            ax2=self._parse_conc(data[3]),
            o2=self._parse_conc(data[4])
        )

    def _parse_exp_vals(self, data: List[int]) -> ExpVals:
        """Parse expiration values (ID 0x01)"""
        return ExpVals(
            co2=self._parse_conc(data[0]),
            n2o=self._parse_conc(data[1]),
            ax1=self._parse_conc(data[2]),
            ax2=self._parse_conc(data[3]),
            o2=self._parse_conc(data[4])
        )

    def _parse_mom_vals(self, data: List[int]) -> MomVals:
        """Parse momentary values (ID 0x02)"""
        return MomVals(
            co2=self._parse_conc(data[0]),
            n2o=self._parse_conc(data[1]),
            ax1=self._parse_conc(data[2]),
            ax2=self._parse_conc(data[3]),
            o2=self._parse_conc(data[4])
        )

    def _parse_gen_vals(self, data: List[int]) -> GenVals:
        """Parse general values (ID 0x03)"""
        resp_rate = None if data[0] == 0xFF else data[0]
        time_since_breath = None if data[1] == 0xFF else data[1]
        
        primary = None
        if data[2] != 0xFF:
            primary = AgentID(data[2])
        
        secondary = None
        if data[3] != 0xFF:
            secondary = AgentID(data[3])
        
        atm_pressure = None
        if data[4] != 0xFF and data[5] != 0xFF:
            atm_pressure = ((data[4] << 8 | data[5]) / 10.0)

        return GenVals(resp_rate, time_since_breath, primary, secondary, atm_pressure)

    def _parse_sensor_regs(self, data: List[int]) -> SensorRegs:
        """Parse sensor registers (ID 0x04)"""
        mode = SensorMode(data[0] & 0x07)
        
        error = SensorErrorReg(
            sw_err=(data[2] & 0x01) != 0,
            hw_err=(data[2] & 0x02) != 0,
            mfail=(data[2] & 0x04) != 0,
            uncal=(data[2] & 0x08) != 0
        )
        
        adapter = AdapterStatusReg(
            repl_adapt=(data[3] & 0x01) != 0,
            no_adapt=(data[3] & 0x02) != 0,
            o2_clogged=(data[3] & 0x04) != 0
        )
        
        data_valid = DataValidReg(
            co2_or=(data[4] & 0x01) != 0,
            n2o_or=(data[4] & 0x02) != 0,
            ax_or=(data[4] & 0x04) != 0,
            o2_or=(data[4] & 0x08) != 0,
            temp_or=(data[4] & 0x10) != 0,
            press_or=(data[4] & 0x20) != 0,
            zero_req=(data[4] & 0x40) != 0
        )
        
        return SensorRegs(SensorModeReg(mode), error, adapter, data_valid)

    def _parse_config_data(self, data: List[int]) -> ConfigData:
        """Parse configuration data (ID 0x05)"""
        return ConfigData(
            o2_fitted=(data[0] & 0x01) != 0,
            co2_fitted=(data[0] & 0x02) != 0,
            n2o_fitted=(data[0] & 0x04) != 0,
            hal_fitted=(data[0] & 0x08) != 0,
            enf_fitted=(data[0] & 0x10) != 0,
            iso_fitted=(data[0] & 0x20) != 0,
            sev_fitted=(data[0] & 0x40) != 0,
            des_fitted=(data[0] & 0x80) != 0,
            hw_rev=(data[1] << 8) | data[2],  # Assuming 2-byte HW rev
            sw_rev_hi=data[3],
            sw_rev_lo=data[4],
            id_cfg=(data[5] & 0x01) != 0,
            comm_proto_rev=data[5] >> 1  # Remaining bits
        )

    def _parse_service_data(self, data: List[int]) -> ServiceData:
        """Parse service data (ID 0x06)"""
        serial_num = (data[0] << 8) | data[1]
        zero_flags = data[2]
        
        return ServiceData(
            serial_num=serial_num,
            zero_disab=(zero_flags & 0x01) != 0,
            zero_in_progress=(zero_flags & 0x02) != 0,
            span_err=(zero_flags & 0x04) != 0,
            span_calib_in_progress=(zero_flags & 0x08) != 0
        )

    @staticmethod
    def _parse_conc(value: int) -> Optional[float]:
        """Parse concentration value (0xFF means no data)"""
        if value == 0xFF:
            return None
        return float(value)


def parse_log_to_csv(log_file: str, csv_file: str):
    """Parse log file and write results to CSV"""
    import csv
    
    parser = GasSensorParser()
    frame_count = 0
    error_count = 0

    # Define CSV columns
    fieldnames = [
        'LineNum', 'FrameID',
        # Status flags
        'BDET', 'APNEA', 'O2_LOW', 'O2_REPL', 'CHK_ADAPT', 'UNSPEC_ACC', 'SENS_ERR', 'O2_CALIB',
        # Waveform data
        'CO2_wave', 'N2O_wave', 'AA1_wave', 'AA2_wave', 'O2_wave',
        # Slow data - ID 0x00
        'CO2_insp', 'N2O_insp', 'AA1_insp', 'AA2_insp', 'O2_insp',
        # Slow data - ID 0x01
        'CO2_exp', 'N2O_exp', 'AA1_exp', 'AA2_exp', 'O2_exp',
        # Slow data - ID 0x02
        'CO2_mom', 'N2O_mom', 'AA1_mom', 'AA2_mom', 'O2_mom',
        # Slow data - ID 0x03
        'RespRate', 'TimeSinceBreath', 'PrimaryAgent', 'SecondaryAgent', 'AtmPressure',
        # Slow data - ID 0x04
        'SensorMode', 'SensorError', 'AdapterStatus', 'DataValid',
        # Slow data - ID 0x05
        'O2_fitted', 'CO2_fitted', 'N2O_fitted', 'HAL_fitted', 'ENF_fitted', 'ISO_fitted', 'SEV_fitted', 'DES_fitted',
        'HWRev', 'SWRev', 'IDCfg', 'CommProtoRev',
        # Slow data - ID 0x06
        'SerialNum', 'ZeroDisab', 'ZeroInProgress', 'SpanErr', 'SpanCalibInProgress'
    ]

    try:
        with open(log_file, 'r') as f_in, open(csv_file, 'w', newline='') as f_out:
            writer = csv.DictWriter(f_out, fieldnames=fieldnames)
            writer.writeheader()

            for line_num, line in enumerate(f_in, 1):
                line = line.strip()
                if not line:
                    continue

                frame = parser.parse_hex_line(line)
                if frame:
                    frame_count += 1
                    row = _frame_to_csv_row(frame, line_num)
                    writer.writerow(row)
                else:
                    error_count += 1

        return frame_count, error_count

    except FileNotFoundError:
        print(f"ERROR: File '{log_file}' not found")
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)


def _frame_to_csv_row(frame: DataFrame, line_num: int) -> dict:
    """Convert a parsed frame to a CSV row dictionary"""
    row = {
        'LineNum': line_num,
        'FrameID': frame.frame_id,
        # Status flags
        'BDET': int(frame.status.bdet),
        'APNEA': int(frame.status.apnea),
        'O2_LOW': int(frame.status.o2_low),
        'O2_REPL': int(frame.status.o2_repl),
        'CHK_ADAPT': int(frame.status.chk_adapt),
        'UNSPEC_ACC': int(frame.status.unspec_acc),
        'SENS_ERR': int(frame.status.sens_err),
        'O2_CALIB': int(frame.status.o2_calib),
        # Waveform data
        'CO2_wave': f"{frame.waveform.co2:.2f}" if frame.waveform.co2 != 0 or frame.frame_id != 0 else "",
        'N2O_wave': f"{frame.waveform.n2o:.2f}" if frame.waveform.n2o != 0 or frame.frame_id != 0 else "",
        'AA1_wave': f"{frame.waveform.aa1:.2f}" if frame.waveform.aa1 != 0 or frame.frame_id != 0 else "",
        'AA2_wave': f"{frame.waveform.aa2:.2f}" if frame.waveform.aa2 != 0 or frame.frame_id != 0 else "",
        'O2_wave': f"{frame.waveform.o2:.2f}" if frame.waveform.o2 != 0 or frame.frame_id != 0 else "",
    }

    # Add slow data based on frame ID
    if frame.frame_id == 0x00 and isinstance(frame.slow_data, InspVals):
        row['CO2_insp'] = f"{frame.slow_data.co2:.0f}" if frame.slow_data.co2 is not None else ""
        row['N2O_insp'] = f"{frame.slow_data.n2o:.0f}" if frame.slow_data.n2o is not None else ""
        row['AA1_insp'] = f"{frame.slow_data.ax1:.0f}" if frame.slow_data.ax1 is not None else ""
        row['AA2_insp'] = f"{frame.slow_data.ax2:.0f}" if frame.slow_data.ax2 is not None else ""
        row['O2_insp'] = f"{frame.slow_data.o2:.0f}" if frame.slow_data.o2 is not None else ""

    elif frame.frame_id == 0x01 and isinstance(frame.slow_data, ExpVals):
        row['CO2_exp'] = f"{frame.slow_data.co2:.0f}" if frame.slow_data.co2 is not None else ""
        row['N2O_exp'] = f"{frame.slow_data.n2o:.0f}" if frame.slow_data.n2o is not None else ""
        row['AA1_exp'] = f"{frame.slow_data.ax1:.0f}" if frame.slow_data.ax1 is not None else ""
        row['AA2_exp'] = f"{frame.slow_data.ax2:.0f}" if frame.slow_data.ax2 is not None else ""
        row['O2_exp'] = f"{frame.slow_data.o2:.0f}" if frame.slow_data.o2 is not None else ""

    elif frame.frame_id == 0x02 and isinstance(frame.slow_data, MomVals):
        row['CO2_mom'] = f"{frame.slow_data.co2:.0f}" if frame.slow_data.co2 is not None else ""
        row['N2O_mom'] = f"{frame.slow_data.n2o:.0f}" if frame.slow_data.n2o is not None else ""
        row['AA1_mom'] = f"{frame.slow_data.ax1:.0f}" if frame.slow_data.ax1 is not None else ""
        row['AA2_mom'] = f"{frame.slow_data.ax2:.0f}" if frame.slow_data.ax2 is not None else ""
        row['O2_mom'] = f"{frame.slow_data.o2:.0f}" if frame.slow_data.o2 is not None else ""

    elif frame.frame_id == 0x03 and isinstance(frame.slow_data, GenVals):
        row['RespRate'] = frame.slow_data.resp_rate if frame.slow_data.resp_rate is not None else ""
        row['TimeSinceBreath'] = frame.slow_data.time_since_breath if frame.slow_data.time_since_breath is not None else ""
        row['PrimaryAgent'] = frame.slow_data.primary_agent.name if frame.slow_data.primary_agent else ""
        row['SecondaryAgent'] = frame.slow_data.secondary_agent.name if frame.slow_data.secondary_agent else ""
        row['AtmPressure'] = f"{frame.slow_data.atm_pressure:.1f}" if frame.slow_data.atm_pressure is not None else ""

    elif frame.frame_id == 0x04 and isinstance(frame.slow_data, SensorRegs):
        row['SensorMode'] = frame.slow_data.mode.mode.name
        row['SensorError'] = str(frame.slow_data.error)
        row['AdapterStatus'] = str(frame.slow_data.adapter)
        row['DataValid'] = str(frame.slow_data.data_valid)

    elif frame.frame_id == 0x05 and isinstance(frame.slow_data, ConfigData):
        row['O2_fitted'] = int(frame.slow_data.o2_fitted)
        row['CO2_fitted'] = int(frame.slow_data.co2_fitted)
        row['N2O_fitted'] = int(frame.slow_data.n2o_fitted)
        row['HAL_fitted'] = int(frame.slow_data.hal_fitted)
        row['ENF_fitted'] = int(frame.slow_data.enf_fitted)
        row['ISO_fitted'] = int(frame.slow_data.iso_fitted)
        row['SEV_fitted'] = int(frame.slow_data.sev_fitted)
        row['DES_fitted'] = int(frame.slow_data.des_fitted)
        row['HWRev'] = f"0x{frame.slow_data.hw_rev:04X}"
        row['SWRev'] = f"0x{frame.slow_data.sw_rev_hi:02X}{frame.slow_data.sw_rev_lo:02X}"
        row['IDCfg'] = int(frame.slow_data.id_cfg)
        row['CommProtoRev'] = frame.slow_data.comm_proto_rev

    elif frame.frame_id == 0x06 and isinstance(frame.slow_data, ServiceData):
        row['SerialNum'] = f"0x{frame.slow_data.serial_num:04X}"
        row['ZeroDisab'] = int(frame.slow_data.zero_disab)
        row['ZeroInProgress'] = int(frame.slow_data.zero_in_progress)
        row['SpanErr'] = int(frame.slow_data.span_err)
        row['SpanCalibInProgress'] = int(frame.slow_data.span_calib_in_progress)

    return row


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 parse_sensor_log.py <log_file> [--csv <output_csv>]")
        print()
        print("Examples:")
        print("  python3 parse_sensor_log.py log.txt          # Text output to stdout")
        print("  python3 parse_sensor_log.py log.txt --csv output.csv  # CSV output")
        sys.exit(1)

    log_file = sys.argv[1]
    
    # Check if CSV output is requested
    csv_mode = False
    csv_file = None
    if len(sys.argv) >= 4 and sys.argv[2] == '--csv':
        csv_mode = True
        csv_file = sys.argv[3]
    
    if csv_mode:
        # CSV output mode
        frame_count, error_count = parse_log_to_csv(log_file, csv_file)
        print(f"CSV file '{csv_file}' generated successfully!")
        print(f"Total frames parsed: {frame_count}")
        print(f"Errors: {error_count}")
    else:
        # Text output mode (original)
        parser = GasSensorParser()
        frame_count = 0
        error_count = 0

        print("=" * 80)
        print("Anesthetic Gas Sensor Log Parser")
        print("=" * 80)

        try:
            with open(log_file, 'r') as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if not line:
                        continue

                    frame = parser.parse_hex_line(line)
                    if frame:
                        frame_count += 1
                        print(f"\nFrame {frame_count} (Line {line_num}):")
                        print(frame)
                    else:
                        error_count += 1

        except FileNotFoundError:
            print(f"ERROR: File '{log_file}' not found")
            sys.exit(1)
        except Exception as e:
            print(f"ERROR: {e}")
            sys.exit(1)

        print("\n" + "=" * 80)
        print(f"Total frames parsed: {frame_count}")
        print(f"Errors: {error_count}")
        print("=" * 80)


if __name__ == "__main__":
    main()
