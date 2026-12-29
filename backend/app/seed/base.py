"""Data every store needs, demo or not: roles, categories, GST rates, specification fields, synonyms, shipping rules."""

CATEGORIES = [  # name, art, blurb, [(subcategory, art)]
    ("Development boards", "board", "The brains of the build: microcontrollers, single-board computers and what plugs into them.",
     [("Arduino", "board"), ("ESP32", "chip"), ("ESP8266", "chip"), ("Raspberry Pi", "board"), ("STM32", "chip"), ("RP2040", "chip"), ("Microcontrollers", "chip"), ("Development board accessories", "wire")]),
    ("Sensors", "sensor", "Let your project see, feel and measure the world around it.",
     [("Temperature sensors", "sensor"), ("Humidity sensors", "leaf"), ("Ultrasonic sensors", "eye"), ("IR sensors", "sensor"), ("LiDAR sensors", "eye"), ("Gas sensors", "cloud"), ("IMU sensors", "chip"), ("Pressure sensors", "sensor"), ("RFID and NFC", "card"),
      ("Current and voltage sensors", "chip"), ("Motion sensors", "eye"), ("Soil moisture sensors", "leaf")]),
    ("Robotics", "robot", "Motors, drivers, wheels and frames that turn code into movement.",
     [("DC motors", "motor"), ("Servo motors", "motor"), ("Stepper motors", "motor"), ("BLDC motors", "motor"), ("Motor drivers", "module"), ("Robot chassis", "robot"), ("Wheels", "wheel"), ("Encoders", "wheel"), ("Robotic arms", "arm"), ("Grippers", "arm"),
      ("AMR and AGV components", "robot"), ("Mechanical accessories", "tool")]),
    ("Electronics", "resistor", "The everyday parts drawer, from resistors to displays.",
     [("Resistors", "resistor"), ("Capacitors", "resistor"), ("Diodes", "resistor"), ("Transistors", "chip"), ("MOSFETs", "chip"), ("Integrated circuits", "chip"), ("Relays", "module"), ("Switches", "module"), ("LEDs", "display"), ("Buzzers", "mic"), ("Connectors", "wire"), ("PCBs", "board"),
      ("Breadboards", "board"), ("Jumper wires", "wire"), ("Display modules", "display")]),
    ("Communication modules", "cloud", "Wi-Fi, Bluetooth, LoRa, GPS and wired buses for projects that talk.",
     [("Wi-Fi", "cloud"), ("Bluetooth", "module"), ("LoRa", "module"), ("GSM", "module"), ("GPS", "module"), ("Zigbee", "module"), ("Wireless RF", "module"), ("RS485", "module"), ("CAN bus", "module")]),
    ("Power and batteries", "battery", "Cells, chargers, converters and supplies to keep it all running.",
     [("Batteries", "battery"), ("Battery management systems", "module"), ("Battery chargers", "battery"), ("DC-DC converters", "module"), ("Power supplies", "battery"), ("Voltage regulators", "chip"), ("Solar panels", "solar"), ("Adapters", "battery")]),
    ("Tools and accessories", "tool", "Bench tools for building, measuring and fixing.",
     [("Soldering stations", "tool"), ("Multimeters", "display"), ("Screwdrivers", "tool"), ("Wire cutters", "tool"), ("Crimping tools", "tool"), ("Electronic testing instruments", "display"), ("3D printing accessories", "wheel")]),
    ("Educational kits", "kit", "Everything for one project in one box, for homes, schools and colleges.",
     [("Arduino starter kits", "kit"), ("ESP32 starter kits", "kit"), ("Robotics starter kits", "robot"), ("IoT kits", "home"), ("Science project kits", "kit"), ("STEM kits", "kit"), ("AI robotics kits", "camera"), ("School laboratory kits", "kit"), ("College engineering kits", "arm"),
      ("Industrial automation kits", "module"), ("Custom project kits", "kit")]),
]

TAX = [("GST 18%", 18, "Most electronics. Confirm each HSN code with your accountant."), ("GST 5%", 5, "Solar cells and panels, among others. Confirm with your accountant."), ("GST 0%", 0, "Exempt goods only. Confirm with your accountant."), ("GST 40%", 40, "Listed luxury and sin goods. Rarely used here. Confirm with your accountant.")]

SPECS = [  # key, label, unit, type, group, category slugs, filterable
    ("mcu", "Microcontroller", "", "text", "Core", ["development-boards"], True), ("clock", "Clock speed", "MHz", "number", "Core", ["development-boards"], False), ("flash", "Flash memory", "", "text", "Core", ["development-boards"], False),
    ("ram", "RAM", "", "text", "Core", ["development-boards"], False), ("gpio", "Digital I/O pins", "", "number", "Core", ["development-boards"], False), ("analog_inputs", "Analog inputs", "", "number", "Core", ["development-boards"], False),
    ("logic_level", "Logic level", "", "text", "Electrical", [], True), ("wireless", "Wireless", "", "text", "Connectivity", ["development-boards", "communication-modules"], True), ("interface", "Interface", "", "text", "Connectivity", [], True), ("usb", "USB connector", "", "text", "Connectivity", ["development-boards"], True),
    ("measures", "Measures", "", "text", "Sensing", ["sensors"], True), ("range", "Measuring range", "", "text", "Sensing", ["sensors"], False), ("accuracy", "Accuracy", "", "text", "Sensing", ["sensors"], False),
    ("rpm", "Speed", "RPM", "number", "Mechanical", ["robotics"], True), ("torque", "Torque", "", "text", "Mechanical", ["robotics"], False), ("shaft", "Shaft", "", "text", "Mechanical", ["robotics"], False), ("gear", "Gear material", "", "text", "Mechanical", ["robotics"], True), ("step_angle", "Step angle", "°", "number", "Mechanical", ["robotics"], False),
    ("channels", "Channels", "", "number", "Electrical", [], True), ("frequency", "Frequency", "", "text", "Connectivity", ["communication-modules"], True), ("chemistry", "Battery chemistry", "", "text", "Electrical", ["power-and-batteries"], True), ("capacity", "Capacity", "mAh", "number", "Electrical", ["power-and-batteries"], True),
    ("output", "Output", "", "text", "Electrical", ["power-and-batteries"], False), ("size", "Size", "", "text", "Physical", [], False), ("pieces", "Pieces in pack", "", "number", "Physical", [], False), ("connector", "Connector", "", "text", "Physical", [], False),
]

SYNONYMS = {  # what people type: what our catalogue calls it
    "obstacle": ["ultrasonic", "infrared", "lidar", "distance"], "distance": ["ultrasonic", "lidar"], "sonar": ["ultrasonic"], "ir": ["infrared"], "infrared": ["ir"], "uno": ["arduino"], "nodemcu": ["esp8266"], "rpi": ["raspberry"], "raspi": ["raspberry"], "pico": ["rp2040"], "blue pill": ["stm32"], "gyro": ["imu", "accelerometer"],
    "accelerometer": ["imu"], "bms": ["battery management"], "lipo": ["lithium polymer"], "li-ion": ["lithium"], "18650": ["lithium"], "smps": ["power supply"], "buck": ["step-down"], "boost": ["step-up"], "oled": ["display"], "lcd": ["display"], "screen": ["display"], "wifi": ["wi-fi", "esp32", "esp8266"], "ble": ["bluetooth"],
    "bot": ["robot"], "robo": ["robot"], "line follower": ["line", "infrared"], "steper": ["stepper"], "stepper": ["nema"], "motor controller": ["motor driver"], "h-bridge": ["motor driver"], "h bridge": ["motor driver"], "smoke": ["gas"], "lpg": ["gas"], "nfc": ["rfid"], "rc522": ["rfid"], "water": ["soil", "moisture"], "plant": ["soil"],
    "irrigation": ["soil", "relay"], "dmm": ["multimeter"], "iron": ["soldering"], "filament": ["pla", "3d printing"], "agv": ["amr"], "dupont": ["jumper"], "gsm": ["sim800"], "cable": ["wire", "jumper"], "cell": ["battery"], "voice": ["bluetooth", "microphone"], "camera": ["esp32-cam"], "microcontroller": ["board"], "tyre": ["wheel"],
}

SHIPPING_RULES = [  # sample rates. Delivery days stay empty until the store owner sets them or a courier is connected
    {"name": "Standard delivery", "method": "standard", "base_rate": 60, "per_extra_500g": 35, "max_weight_g": 30000, "cod_allowed": True, "priority": 0},
    {"name": "Standard delivery, North East and islands", "method": "standard", "state_codes": ["12", "13", "14", "15", "16", "17", "18", "11", "35", "31", "38", "01"], "base_rate": 110, "per_extra_500g": 70, "max_weight_g": 15000, "cod_allowed": False, "priority": 10},
]
RESTRICTIONS = [
    {"shipping_class": "lithium", "state_codes": ["35", "31"], "message": "Lithium batteries cannot be delivered to island addresses, because parcels there travel by air."},
    {"shipping_class": "hazardous", "state_codes": ["35", "31"], "message": "Lead-acid batteries cannot be delivered to island addresses."},
    {"shipping_class": "hazardous", "message": "Lead-acid batteries are prepaid only.", "block_cod_only": True},
]
