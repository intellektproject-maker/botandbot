import Image from "next/image";
import { cn } from "@/lib/format";

/** Studio pictures made for this store, one per kind of product. A product shows its own as soon as it has a photo. */
const NAMES = "uno mega pi protoboard nano esp32 pico bluepill imu current ina rs485 can stepstick dips dip28 mosfet transistor dht11 dht22 bme gas esp01 oled lcd multimeter analyser ultrasonic tfluna lidar pir acrylic kit-arduino kit-avoider kit-iot kit-lab kit-industrial kit-irrigation kit-ai soil pump leds buzzer driver driver-small driver-high relay buttons bluetooth zigbee nrf lora gsm gps bms charger buck boost gearmotor n20 motor-encoder servo servo-metal stepper byj bldc resistors capacitors diodes chassis chassis-4wd amr robot robot-line robot-custom probe ir line solar standoffs iron iron-pen screwdriver stripper crimper wheel mecanum wheel-rubber knob speed spool jst jumpers breadboard arm arm-kit gripper cell pack lipo sla holder charger-wall psu adapter-usb adapter camera rfid rfid-kit";
export const ART_KEYS = NAMES.split(" ");
const known = new Set(ART_KEYS);
export const studio = (name: string) => `/studio/${known.has(name) ? name : "relay"}.webp`;

export function ProductArt({ name, className, title, sizes = "160px", priority }: { name: string; className?: string; title?: string; sizes?: string; priority?: boolean }) {
  return <span className={cn("relative block size-full", className)}><Image src={studio(name)} alt={title ?? ""} fill sizes={sizes} {...(priority && { loading: "eager", fetchPriority: "high" } as const)} className="object-contain" /></span>;
}

/** The mark: two linked robot joints that read as a "b". */
export function Mark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn("size-8", className)} fill="none" aria-hidden>
      <path d="M8 7v13.5" stroke="currentColor" strokeWidth="5.4" strokeLinecap="round" />
      <circle cx="17.6" cy="20.4" r="7.3" stroke="var(--brand)" strokeWidth="5.2" />
      <circle cx="8" cy="7" r="1.5" fill="var(--mark-hole, var(--bg))" /><circle cx="17.6" cy="20.4" r="1.7" fill="currentColor" />
    </svg>
  );
}
