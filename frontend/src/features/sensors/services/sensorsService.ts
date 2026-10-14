import { api } from "@/lib/api";
import type { Row } from "../types";

// Index = level: 0 locations, 1 devices (of a location), 2 sensors (of a device).
const PATHS = [
  { list: () => "/inventory/locations", item: (id: number) => `/inventory/locations/${id}` },
  { list: (id: number) => `/inventory/locations/${id}/devices`, item: (id: number) => `/inventory/devices/${id}` },
  { list: (id: number) => `/inventory/devices/${id}/sensors`, item: (id: number) => `/inventory/sensors/${id}` },
];

export const list = (level: number, parentId: number) => api.get<Row[]>(PATHS[level].list(parentId));
export const create = (level: number, parentId: number, body: unknown) =>
  api.post(PATHS[level].list(parentId), body);
export const update = (level: number, id: number, body: unknown) => api.put(PATHS[level].item(id), body);
export const remove = (level: number, id: number) => api.del(PATHS[level].item(id));
