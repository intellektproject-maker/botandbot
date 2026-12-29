"""Data every store needs, demo or not: roles, categories, GST rates, specification fields, synonyms, shipping rules."""

CATEGORIES = [  # name, art, blurb, [(subcategory, art)]
    ("Development boards", "uno", "The brains of the build: microcontrollers, single-board computers and what plugs into them.",
     [("Arduino", "uno"), ("ESP32", "esp32"), ("ESP8266", "esp32"), ("Raspberry Pi", "pi"), ("STM32", "bluepill"), ("RP2040", "pico"), ("Microcontrollers", "dip28"), ("Development board accessories", "acrylic")]),
    ("Sensors", "ultrasonic", "Let your project see, feel and measure the world around it.",
     [("Temperature sensors", "probe"), ("Humidity sensors", "dht22"), ("Ultrasonic sensors", "ultrasonic"), ("IR sensors", "ir"), ("LiDAR sensors", "lidar"), ("Gas sensors", "gas"), ("IMU sensors", "imu"), ("Pressure sensors", "bme"), ("RFID and NFC", "rfid"),
      ("Current and voltage sensors", "current"), ("Motion sensors", "pir"), ("Soil moisture sensors", "soil")]),
    ("Robotics", "robot", "Motors, drivers, wheels and frames that turn code into movement.",
     [("DC motors", "gearmotor"), ("Servo motors", "servo"), ("Stepper motors", "stepper"), ("BLDC motors", "bldc"), ("Motor drivers", "driver"), ("Robot chassis", "chassis"), ("Wheels", "wheel"), ("Encoders", "knob"), ("Robotic arms", "arm"), ("Grippers", "gripper"),
      ("AMR and AGV components", "amr"), ("Mechanical accessories", "standoffs")]),
    ("Electronics", "breadboard", "The everyday parts drawer, from resistors to displays.",
     [("Resistors", "resistors"), ("Capacitors", "capacitors"), ("Diodes", "diodes"), ("Transistors", "transistor"), ("MOSFETs", "mosfet"), ("Integrated circuits", "dips"), ("Relays", "relay"), ("Switches", "buttons"), ("LEDs", "leds"), ("Buzzers", "buzzer"), ("Connectors", "jst"), ("PCBs", "protoboard"),
      ("Breadboards", "breadboard"), ("Jumper wires", "jumpers"), ("Display modules", "oled")]),
    ("Communication modules", "lora", "Wi-Fi, Bluetooth, LoRa, GPS and wired buses for projects that talk.",
     [("Wi-Fi", "esp01"), ("Bluetooth", "bluetooth"), ("LoRa", "lora"), ("GSM", "gsm"), ("GPS", "gps"), ("Zigbee", "zigbee"), ("Wireless RF", "nrf"), ("RS485", "rs485"), ("CAN bus", "can")]),
    ("Power and batteries", "lipo", "Cells, chargers, converters and supplies to keep it all running.",
     [("Batteries", "pack"), ("Battery management systems", "bms"), ("Battery chargers", "charger"), ("DC-DC converters", "buck"), ("Power supplies", "psu"), ("Voltage regulators", "mosfet"), ("Solar panels", "solar"), ("Adapters", "adapter-usb")]),
    ("Tools and accessories", "multimeter", "Bench tools for building, measuring and fixing.",
     [("Soldering stations", "iron"), ("Multimeters", "multimeter"), ("Screwdrivers", "screwdriver"), ("Wire cutters", "stripper"), ("Crimping tools", "crimper"), ("Electronic testing instruments", "analyser"), ("3D printing accessories", "spool")]),
    ("Educational kits", "kit-arduino", "Everything for one project in one box, for homes, schools and colleges.",
     [("Arduino starter kits", "kit-arduino"), ("ESP32 starter kits", "kit-iot"), ("Robotics starter kits", "robot-line"), ("IoT kits", "rfid-kit"), ("Science project kits", "kit-irrigation"), ("STEM kits", "robot"), ("AI robotics kits", "kit-ai"), ("School laboratory kits", "kit-lab"), ("College engineering kits", "arm-kit"),
      ("Industrial automation kits", "kit-industrial"), ("Custom project kits", "robot-custom")]),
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

# Studio pictures made for this store. Replace them in the admin under Banners when your own photos are ready.
BANNERS = [
    dict(placement="hero", title="Build machines that work", subtitle="Development boards, sensors, motors and complete kits, with the data you need to choose the right part.", image_url="/studio/scenes/hero-1.webp", mobile_image_url="/studio/scenes/hero-1-mobile.webp", video_url="/studio/scenes/hero-1.mp4", theme="dark", link_url="/products", link_label="Shop all parts"),
    dict(placement="hero", title="The right board for every project", subtitle="Compare Arduino, ESP32, Raspberry Pi and STM32 boards by pins, memory and voltage.", image_url="/studio/scenes/hero-2.webp", mobile_image_url="/studio/scenes/hero-2-mobile.webp", theme="light", link_url="/category/development-boards", link_label="Shop boards"),
    dict(placement="hero", title="Labs and classrooms, equipped", subtitle="Kits for schools and colleges, with bulk prices, purchase orders and GST invoices.", image_url="/studio/scenes/hero-3.webp", mobile_image_url="/studio/scenes/hero-3-mobile.webp", theme="light", link_url="/bulk-orders", link_label="Get a bulk quote"),
    dict(placement="promo", title="Motors and drives", subtitle="Servo, stepper and BLDC", image_url="/studio/scenes/promo-1.webp", theme="dark", link_url="/category/robotics", link_label="Shop motors"),
    dict(placement="promo", title="Batteries and power", subtitle="Cells, packs, chargers and converters", image_url="/studio/scenes/promo-2.webp", theme="light", link_url="/category/power-and-batteries", link_label="Shop power"),
]
