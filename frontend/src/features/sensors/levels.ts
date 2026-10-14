import type { Field, Level, Row } from "./types";

export const LEVELS: Level[] = [
  {
    title: "Locations",
    noun: "location",
    idKey: "location_id",
    nameKey: "location_name",
    fields: [
      { key: "location_name", label: "Name", required: true },
      { key: "address", label: "Address" },
      { key: "latitude", label: "Latitude", type: "number" },
      { key: "longitude", label: "Longitude", type: "number" },
      { key: "description", label: "Description", type: "textarea" },
    ],
    shown: ["address"],
  },
  {
    title: "Devices",
    noun: "device",
    idKey: "device_id",
    nameKey: "device_name",
    fields: [
      { key: "device_name", label: "Name", required: true },
      { key: "serial_no", label: "Serial no." },
      { key: "device_type", label: "Type" },
      { key: "firmware_version", label: "Firmware" },
      { key: "installation_date", label: "Installed", type: "date" },
    ],
    shown: ["serial_no", "device_type"],
  },
  {
    title: "Sensors",
    noun: "sensor",
    idKey: "sensor_id",
    nameKey: "sensor_name",
    fields: [
      { key: "sensor_name", label: "Name", required: true },
      { key: "sensor_type", label: "Type", required: true },
      { key: "unit", label: "Unit" },
      { key: "calibration_date", label: "Calibrated", type: "date" },
    ],
    shown: ["sensor_type", "unit"],
  },
];

// Form strings -> API body: blank becomes null, number fields become numbers.
export const toBody = (fields: Field[], v: Record<string, string>, status: string) => ({
  ...Object.fromEntries(
    fields.map((f) => {
      const s = (v[f.key] ?? "").trim();
      return [f.key, s === "" ? null : f.type === "number" ? Number(s) : s];
    }),
  ),
  status,
});

// API row -> form strings (dates are ISO timestamps; <input type="date"> wants YYYY-MM-DD).
export const fromRow = (fields: Field[], r: Row) =>
  Object.fromEntries(
    fields.map((f) => {
      const s = String(r[f.key] ?? "");
      return [f.key, f.type === "date" ? s.slice(0, 10) : s];
    }),
  );
