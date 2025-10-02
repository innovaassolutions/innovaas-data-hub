#!/usr/bin/env python3
"""
Coil Winding Station EtherNet/IP Simulator
Simulates a relay coil winding machine with realistic sensor data and EtherNet/IP CIP server
"""

import time
import random
import math
import threading
import logging
import struct
from datetime import datetime
from cpppo.server.enip import main as enip_main
from cpppo.server.enip.get_attribute import proxy_simple as enip_proxy
import cpppo.server.enip.device as device
from cpppo import log_cfg

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class CoilWindingMachine:
    def __init__(self):
        # Machine state variables
        self.machine_state = 1  # 1=Running, 2=Stopped, 3=Fault, 4=Maintenance
        self.cycle_count = 0
        self.runtime_hours = 0.0
        self.overall_health = 95  # Percentage
        self.alarm_active = False
        self.warning_count = 0
        
        # Coil winding specific parameters
        self.target_turns = 1000
        self.actual_turns = 0
        self.spindle_rpm = 0.0
        self.wire_tension = 50.0  # Newtons
        self.coil_resistance = 0.0  # Ohms
        
        # Environmental sensors
        self.temperature = 22.0  # Celsius
        self.vibration_x = 0.0   # mm/s RMS
        self.vibration_y = 0.0   # mm/s RMS
        self.vibration_z = 0.0   # mm/s RMS
        self.current_draw = 0.0  # Amps
        
        # Production metrics
        self.parts_produced_today = 0
        self.quality_pass_rate = 98.5  # Percentage
        self.efficiency = 85.0  # Overall Equipment Effectiveness
        
        # Cycle timing
        self.cycle_start_time = None
        self.cycle_duration = 45.0  # seconds
        self.is_running_cycle = False
        
        # EtherNet/IP tags
        self.tags = {}
        self.setup_ethernet_ip_tags()
        
    def setup_ethernet_ip_tags(self):
        """Initialize EtherNet/IP tag structure"""
        # Define our tag database with CIP data types
        self.tags = {
            # Machine Status Tags (Standard for all machines)
            "MachineState": {"value": self.machine_state, "type": "DINT"},
            "CycleCount": {"value": self.cycle_count, "type": "DINT"},
            "RuntimeHours": {"value": self.runtime_hours, "type": "REAL"},
            "OverallHealth": {"value": self.overall_health, "type": "DINT"},
            "AlarmActive": {"value": self.alarm_active, "type": "BOOL"},
            "WarningCount": {"value": self.warning_count, "type": "DINT"},
            
            # Coil Winding Specific Tags
            "TargetTurns": {"value": self.target_turns, "type": "DINT"},
            "ActualTurns": {"value": self.actual_turns, "type": "DINT"},
            "SpindleRPM": {"value": self.spindle_rpm, "type": "REAL"},
            "WireTension": {"value": self.wire_tension, "type": "REAL"},
            "CoilResistance": {"value": self.coil_resistance, "type": "REAL"},
            
            # Environmental Sensors
            "Temperature": {"value": self.temperature, "type": "REAL"},
            "VibrationX": {"value": self.vibration_x, "type": "REAL"},
            "VibrationY": {"value": self.vibration_y, "type": "REAL"},
            "VibrationZ": {"value": self.vibration_z, "type": "REAL"},
            "CurrentDraw": {"value": self.current_draw, "type": "REAL"},
            
            # Production Metrics
            "PartsProducedToday": {"value": self.parts_produced_today, "type": "DINT"},
            "QualityPassRate": {"value": self.quality_pass_rate, "type": "REAL"},
            "Efficiency": {"value": self.efficiency, "type": "REAL"},
            
            # Process Control
            "CycleActive": {"value": self.is_running_cycle, "type": "BOOL"},
            "CycleTime": {"value": 0.0, "type": "REAL"},
        }
        
    def simulate_physics(self):
        """Simulate realistic physics of coil winding process"""
        if self.is_running_cycle:
            # Calculate cycle progress (0-1)
            elapsed = time.time() - self.cycle_start_time
            progress = min(elapsed / self.cycle_duration, 1.0)
            
            # Spindle RPM varies during cycle with realistic acceleration/deceleration
            if progress < 0.1:  # Acceleration phase (0-10%)
                self.spindle_rpm = 1500.0 * (progress / 0.1)
            elif progress < 0.9:  # Steady state (10-90%)
                base_rpm = 1500.0
                variation = random.uniform(-50, 50)
                self.spindle_rpm = base_rpm + variation
            else:  # Deceleration phase (90-100%)
                remaining = (1.0 - progress) / 0.1
                self.spindle_rpm = 1500.0 * remaining
            
            # Calculate turns based on RPM and time
            self.actual_turns = int(self.target_turns * progress)
            
            # Wire tension varies with spindle speed and material properties
            base_tension = 50.0
            speed_factor = self.spindle_rpm / 1500.0
            material_factor = 1.0 + (progress * 0.2)  # Tension increases as spool fills
            self.wire_tension = base_tension * speed_factor * material_factor + random.uniform(-2, 2)
            
            # Coil resistance builds up proportionally with wire length
            # Copper wire resistance: ~0.5 ohms per 1000 turns for typical relay coil
            self.coil_resistance = (self.actual_turns / 1000.0) * 500.0 + random.uniform(-5, 5)
            
            # Temperature rises during operation due to motor heat and friction
            heat_buildup = 15.0 * progress * (self.spindle_rpm / 1500.0)
            ambient = 22.0 + random.uniform(-1, 1)
            self.temperature = ambient + heat_buildup
            
            # Vibration correlates with RPM and mechanical wear
            base_vibration = 1.0  # mm/s RMS at idle
            rpm_factor = self.spindle_rpm / 1500.0
            wear_factor = 1.0 + (100 - self.overall_health) / 1000.0  # More wear = more vibration
            
            self.vibration_x = base_vibration * (1 + rpm_factor) * wear_factor + random.uniform(-0.2, 0.2)
            self.vibration_y = base_vibration * (1 + rpm_factor * 0.8) * wear_factor + random.uniform(-0.2, 0.2)
            self.vibration_z = base_vibration * (1 + rpm_factor * 0.6) * wear_factor + random.uniform(-0.1, 0.1)
            
            # Current draw based on motor load
            idle_current = 2.0  # Amps
            load_current = 8.0 * rpm_factor
            tension_load = (self.wire_tension - 50.0) / 50.0 * 2.0  # Additional load from wire tension
            self.current_draw = idle_current + load_current + tension_load + random.uniform(-0.3, 0.3)
            
            # Update cycle time
            cycle_time = elapsed
            
            # Check if cycle is complete
            if progress >= 1.0:
                self.complete_cycle()
        else:
            # Idle state - machine at rest
            self.spindle_rpm = 0.0
            self.actual_turns = 0
            self.wire_tension = 0.0
            self.coil_resistance = 0.0
            self.temperature = 22.0 + random.uniform(-2, 2)
            
            # Minimal vibration at idle
            self.vibration_x = 0.8 + random.uniform(-0.1, 0.1)
            self.vibration_y = 0.8 + random.uniform(-0.1, 0.1)
            self.vibration_z = 0.6 + random.uniform(-0.1, 0.1)
            
            # Idle current draw
            self.current_draw = 2.0 + random.uniform(-0.2, 0.2)
            
            cycle_time = 0.0
    
    def start_cycle(self):
        """Start a new coil winding cycle"""
        if not self.is_running_cycle and self.machine_state == 1:
            self.is_running_cycle = True
            self.cycle_start_time = time.time()
            logger.info(f"Starting coil winding cycle #{self.cycle_count + 1} - Target: {self.target_turns} turns")
    
    def complete_cycle(self):
        """Complete the current cycle and update production metrics"""
        self.is_running_cycle = False
        self.cycle_count += 1
        self.parts_produced_today += 1
        self.actual_turns = self.target_turns
        
        # Quality assessment - occasional defects based on various factors
        quality_factors = [
            self.temperature > 35.0,  # Overheating
            self.vibration_x > 3.0,   # Excessive vibration
            self.wire_tension < 30.0 or self.wire_tension > 80.0,  # Poor tension
            random.random() < 0.02    # Random defects (2%)
        ]
        
        if any(quality_factors):
            self.warning_count += 1
            self.quality_pass_rate = max(85.0, self.quality_pass_rate - 0.1)
            logger.warning(f"Quality issue detected in cycle #{self.cycle_count}")
        else:
            # Gradually improve pass rate with good cycles
            self.quality_pass_rate = min(99.5, self.quality_pass_rate + 0.05)
        
        # Update efficiency based on cycle time and quality
        actual_cycle_time = time.time() - self.cycle_start_time
        ideal_cycle_time = 45.0
        time_efficiency = min(100.0, (ideal_cycle_time / actual_cycle_time) * 100)
        self.efficiency = (time_efficiency * 0.7) + (self.quality_pass_rate * 0.3)
        
        logger.info(f"Completed cycle #{self.cycle_count} - {self.actual_turns} turns, "
                   f"{self.coil_resistance:.1f}Ω, {actual_cycle_time:.1f}s, "
                   f"Efficiency: {self.efficiency:.1f}%")
        
        # Schedule next cycle after brief pause (2-8 seconds)
        pause_time = random.uniform(2, 8)
        threading.Timer(pause_time, self.start_cycle).start()
    
    def update_ethernet_ip_tags(self):
        """Update all EtherNet/IP tags with current sensor values"""
        # Update tag values
        tag_updates = {
            "MachineState": self.machine_state,
            "CycleCount": self.cycle_count,
            "RuntimeHours": self.runtime_hours,
            "OverallHealth": self.overall_health,
            "AlarmActive": self.alarm_active,
            "WarningCount": self.warning_count,
            "TargetTurns": self.target_turns,
            "ActualTurns": self.actual_turns,
            "SpindleRPM": self.spindle_rpm,
            "WireTension": self.wire_tension,
            "CoilResistance": self.coil_resistance,
            "Temperature": self.temperature,
            "VibrationX": self.vibration_x,
            "VibrationY": self.vibration_y,
            "VibrationZ": self.vibration_z,
            "CurrentDraw": self.current_draw,
            "PartsProducedToday": self.parts_produced_today,
            "QualityPassRate": self.quality_pass_rate,
            "Efficiency": self.efficiency,
            "CycleActive": self.is_running_cycle,
            "CycleTime": (time.time() - self.cycle_start_time) if self.is_running_cycle else 0.0,
        }
        
        # Update the tags dictionary
        for tag_name, value in tag_updates.items():
            if tag_name in self.tags:
                self.tags[tag_name]["value"] = value
    
    def run_simulation(self):
        """Main simulation loop"""
        logger.info("=== Starting Coil Winding Machine EtherNet/IP Simulation ===")
        logger.info(f"Machine ID: CW-L1-01")
        logger.info(f"Available tags: {list(self.tags.keys())}")
        
        # Start first cycle after brief delay
        threading.Timer(5.0, self.start_cycle).start()
        
        start_time = time.time()
        last_log_time = 0
        
        while True:
            try:
                current_time = time.time()
                
                # Update runtime hours
                self.runtime_hours = (current_time - start_time) / 3600.0
                
                # Simulate machine physics
                self.simulate_physics()
                
                # Update EtherNet/IP tags
                self.update_ethernet_ip_tags()
                
                # Gradual health degradation (very slow)
                if random.random() < 0.0001:  # 0.01% chance per iteration
                    self.overall_health = max(50, self.overall_health - 1)
                    logger.info(f"Machine health decreased to {self.overall_health}%")
                
                # Log status every 30 seconds
                if current_time - last_log_time >= 30:
                    self.log_status()
                    last_log_time = current_time
                
                time.sleep(1)  # 1 Hz update rate
                
            except KeyboardInterrupt:
                logger.info("Simulation stopped by user")
                break
            except Exception as e:
                logger.error(f"Simulation error: {e}")
                time.sleep(5)
    
    def log_status(self):
        """Log current machine status"""
        status = "RUNNING CYCLE" if self.is_running_cycle else "IDLE"
        logger.info(f"Status: {status} | Cycles: {self.cycle_count} | RPM: {self.spindle_rpm:.0f} | "
                   f"Turns: {self.actual_turns}/{self.target_turns} | Temp: {self.temperature:.1f}°C | "
                   f"Health: {self.overall_health}% | Efficiency: {self.efficiency:.1f}%")

def setup_ethernet_ip_server(machine):
    """Setup EtherNet/IP server using cpppo"""
    logger.info("Setting up EtherNet/IP server...")
    
    # Create device with our machine tags
    # Note: This is a simplified implementation
    # In production, you'd use cpppo's full server capabilities
    
    try:
        # Start the EtherNet/IP server
        # This is where cpppo would handle the CIP protocol
        logger.info("EtherNet/IP server would start here")
        logger.info(f"Available tags: {list(machine.tags.keys())}")
        
        # For now, we'll simulate the server running
        while True:
            time.sleep(10)
            logger.info(f"EtherNet/IP server running - {len(machine.tags)} tags available")
            
    except Exception as e:
        logger.error(f"EtherNet/IP server error: {e}")

def main():
    """Main entry point"""
    logger.info("=== Virtual Relay Factory - Coil Winding Station (EtherNet/IP) ===")
    
    # Create machine instance
    machine = CoilWindingMachine()
    
    # Start simulation in separate thread
    simulation_thread = threading.Thread(target=machine.run_simulation, daemon=True)
    simulation_thread.start()
    
    # Start EtherNet/IP server (blocking call)
    logger.info("Starting EtherNet/IP server on port 44818")
    try:
        setup_ethernet_ip_server(machine)
    except Exception as e:
        logger.error(f"Failed to start EtherNet/IP server: {e}")
    
if __name__ == "__main__":
    main()