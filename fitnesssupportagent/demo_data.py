from __future__ import annotations


CATALOG = {
    "FIT-TR-2000": {
        "display_name": "FitForge TrailRunner 2000",
        "category": "treadmill",
        "aliases": ["trailrunner 2000", "trail runner 2000", "tr 2000", "fit tr 2000"],
        "serial_prefixes": ["TR2", "TR20"],
        "warranty": {"frame_years": 10, "parts_years": 2, "labor_years": 1},
    },
    "FIT-TR-3000": {
        "display_name": "FitForge TrailRunner 3000",
        "category": "treadmill",
        "aliases": ["trailrunner 3000", "trail runner 3000", "tr 3000", "fit tr 3000"],
        "serial_prefixes": ["TR3", "TR30"],
        "warranty": {"frame_years": 12, "parts_years": 3, "labor_years": 1},
    },
    "FIT-BK-1000": {
        "display_name": "FitForge PulseBike 1000",
        "category": "smart bike",
        "aliases": ["pulsebike 1000", "smart bike 1000", "bike 1000", "bk 1000"],
        "serial_prefixes": ["BK1", "BK10"],
        "warranty": {"frame_years": 8, "parts_years": 1, "labor_years": 1},
    },
    "FIT-RW-500": {
        "display_name": "FitForge RowFlow 500",
        "category": "rower",
        "aliases": ["rowflow 500", "rower 500", "rw 500"],
        "serial_prefixes": ["RW5", "RW50"],
        "warranty": {"frame_years": 5, "parts_years": 2, "labor_years": 1},
    },
    "FIT-CB-750": {
        "display_name": "FitForge CableCore 750",
        "category": "cable system",
        "aliases": ["cablecore 750", "cable system 750", "cb 750"],
        "serial_prefixes": ["CB7", "CB75"],
        "warranty": {"frame_years": 7, "parts_years": 1, "labor_years": 1},
    },
}


ISSUE_PLAYBOOKS = {
    "power_console": {
        "title": "Power or console issue",
        "manual_topic": "power_console",
        "steps": [
            "Confirm the safety key or power switch is engaged and the outlet has power.",
            "Inspect the console cable connection at the mast and reseat it once.",
            "Perform a full power cycle: unplug for 60 seconds, then restart.",
        ],
    },
    "belt_slip": {
        "title": "Belt slipping or alignment issue",
        "manual_topic": "belt_slip",
        "steps": [
            "Walk the belt slowly and confirm the rear roller tension is even on both sides.",
            "Check for debris under the deck and clear any visible obstruction.",
            "Adjust alignment in quarter-turn increments and retest at low speed.",
        ],
    },
    "calibration": {
        "title": "Calibration or sensor issue",
        "manual_topic": "calibration",
        "steps": [
            "Start the built-in calibration routine from the console menu.",
            "Verify the machine is level and the sensor area is clean.",
            "Repeat the calibration after a hard restart.",
        ],
    },
    "noise_vibration": {
        "title": "Noise or vibration issue",
        "manual_topic": "noise_vibration",
        "steps": [
            "Check every visible fastener in the affected assembly for looseness.",
            "Inspect the moving joint for worn bushings or contact marks.",
            "Run the machine at low intensity and note the exact location of the noise.",
        ],
    },
    "connectivity": {
        "title": "Bluetooth, Wi-Fi, or app connectivity issue",
        "manual_topic": "connectivity",
        "steps": [
            "Verify the machine is within range of the router or paired device.",
            "Forget the device in the app, then pair again from scratch.",
            "Power cycle the machine and the phone or tablet before retrying.",
        ],
    },
    "parts_request": {
        "title": "Replacement part request",
        "manual_topic": "parts_lookup",
        "steps": [
            "Confirm the exact replacement part needed from the affected assembly.",
            "Check whether the part is covered by warranty before collecting payment.",
            "If the part is not covered, capture payment and place the order.",
        ],
    },
    "general_question": {
        "title": "General support question",
        "manual_topic": "general_support",
        "steps": [
            "Collect the symptom in one sentence so the correct manual section can be used.",
            "Ask whether the issue happens constantly or only during a specific activity.",
            "Narrow the request to a single issue ticket before continuing.",
        ],
    },
}


MANUAL_LIBRARY = {
    "FIT-TR-2000": {
        "power_console": (
            "TrailRunner 2000 service manual, power and console section: the machine should"
            " receive a steady 120V supply, the safety key must be seated, and the console"
            " harness must be fully latched before diagnostics continue."
        ),
        "belt_slip": (
            "TrailRunner 2000 service manual, belt section: belt tracking is adjusted from"
            " the rear roller bolts, quarter-turn at a time, with a low-speed test after each"
            " change. The deck should be free of dust and friction damage."
        ),
        "calibration": (
            "TrailRunner 2000 service manual, calibration section: access the calibration"
            " menu from the console, keep the belt empty, and allow the machine to complete"
            " the full speed sweep before power cycling."
        ),
        "noise_vibration": (
            "TrailRunner 2000 service manual, noise section: inspect motor mounts, front"
            " roller bearings, and deck fasteners. Persistent vibration usually comes from a"
            " loose bracket or worn roller assembly."
        ),
        "connectivity": (
            "TrailRunner 2000 service manual, connectivity section: the Bluetooth module"
            " pairs only after the console is awake and the app is refreshed. Remove stale"
            " pairings before reconnecting."
        ),
        "parts_lookup": (
            "TrailRunner 2000 parts section: the running belt, deck, motor controller, and"
            " console harness are the most frequently replaced items. Match the part number to"
            " the revision code on the serial label."
        ),
        "general_support": (
            "TrailRunner 2000 general support: collect the exact symptom, the operating mode,"
            " and whether the issue is reproducible during a short test session."
        ),
    },
    "FIT-TR-3000": {
        "power_console": "TrailRunner 3000 power and console checks follow the same 120V verification and harness reseat flow.",
        "belt_slip": "TrailRunner 3000 belt alignment uses rear roller tension in small increments and a brief test run.",
        "calibration": "TrailRunner 3000 calibration requires a full empty-belt cycle from the maintenance menu.",
        "noise_vibration": "TrailRunner 3000 noise diagnostics focus on the motor mount, deck bolts, and front roller assembly.",
        "connectivity": "TrailRunner 3000 connectivity troubleshooting starts with console wake-up and fresh pairing.",
        "parts_lookup": "TrailRunner 3000 parts lookups should match the revision code and the exploded-view diagram.",
        "general_support": "TrailRunner 3000 general support collects the exact symptom and operating context before diagnostics.",
    },
    "FIT-BK-1000": {
        "power_console": "PulseBike 1000 power checks verify the power brick, display harness, and display wake sequence.",
        "belt_slip": "PulseBike 1000 resistance and drive issues are traced from the crank, belt cover, and pedal assembly.",
        "calibration": "PulseBike 1000 calibration uses the flywheel sensor and console resistance test.",
        "noise_vibration": "PulseBike 1000 noise checks focus on pedal arms, crank bolts, and flywheel clearance.",
        "connectivity": "PulseBike 1000 connectivity issues usually involve app pairing, Bluetooth range, or stale device records.",
        "parts_lookup": "PulseBike 1000 parts requests commonly involve pedals, display harnesses, and resistance knobs.",
        "general_support": "PulseBike 1000 general support starts by confirming ride mode, resistance level, and the observed symptom.",
    },
    "FIT-RW-500": {
        "power_console": "RowFlow 500 console checks verify power, cable routing, and the main display harness.",
        "belt_slip": "RowFlow 500 belt or strap tracking issues are usually caused by tension imbalance or pulley wear.",
        "calibration": "RowFlow 500 calibration uses the console maintenance menu and a quiet stroke test.",
        "noise_vibration": "RowFlow 500 noise diagnostics focus on the rail, seat rollers, and handle return path.",
        "connectivity": "RowFlow 500 connectivity issues typically involve Bluetooth pairing and app cache reset.",
        "parts_lookup": "RowFlow 500 parts requests often involve the strap, handle, seat rollers, or console harness.",
        "general_support": "RowFlow 500 general support begins with the exact symptom, stroke count, and operating mode.",
    },
    "FIT-CB-750": {
        "power_console": "CableCore 750 console checks verify the power inlet, stack sensor cable, and display wake sequence.",
        "belt_slip": "CableCore 750 cable path or carriage issues are traced through pulley alignment and tension balance.",
        "calibration": "CableCore 750 calibration uses the stack sensor and a short resistance sweep.",
        "noise_vibration": "CableCore 750 noise diagnostics focus on pulleys, bushings, and attachment points.",
        "connectivity": "CableCore 750 connectivity issues are usually app pairing, Bluetooth cache, or console firmware related.",
        "parts_lookup": "CableCore 750 parts requests usually involve pulleys, cables, handles, or the console harness.",
        "general_support": "CableCore 750 general support starts by narrowing the exact symptom and the affected station.",
    },
}


PARTS_CATALOG = {
    "FIT-TR-2000": {
        "belt_slip": {"part_number": "TR2000-RB-01", "part_name": "Running Belt", "price": 89.0},
        "power_console": {"part_number": "TR2000-CH-02", "part_name": "Console Harness", "price": 54.0},
        "noise_vibration": {"part_number": "TR2000-MM-03", "part_name": "Motor Mount Kit", "price": 36.0},
    },
    "FIT-TR-3000": {
        "belt_slip": {"part_number": "TR3000-RB-01", "part_name": "Running Belt", "price": 102.0},
        "power_console": {"part_number": "TR3000-CH-02", "part_name": "Console Harness", "price": 58.0},
        "noise_vibration": {"part_number": "TR3000-MM-03", "part_name": "Motor Mount Kit", "price": 42.0},
    },
    "FIT-BK-1000": {
        "power_console": {"part_number": "BK1000-PS-01", "part_name": "Power Supply", "price": 32.0},
        "noise_vibration": {"part_number": "BK1000-PA-02", "part_name": "Pedal Arm Kit", "price": 44.0},
        "parts_request": {"part_number": "BK1000-DH-03", "part_name": "Display Harness", "price": 28.0},
    },
    "FIT-RW-500": {
        "power_console": {"part_number": "RW500-CH-01", "part_name": "Console Harness", "price": 39.0},
        "noise_vibration": {"part_number": "RW500-RL-02", "part_name": "Seat Roller Kit", "price": 31.0},
        "parts_request": {"part_number": "RW500-STR-03", "part_name": "Handle Strap", "price": 26.0},
    },
    "FIT-CB-750": {
        "power_console": {"part_number": "CB750-CH-01", "part_name": "Console Harness", "price": 41.0},
        "noise_vibration": {"part_number": "CB750-PL-02", "part_name": "Pulley Kit", "price": 35.0},
        "parts_request": {"part_number": "CB750-HL-03", "part_name": "Handle Attachment", "price": 29.0},
    },
}
