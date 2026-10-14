export type Row = Record<string, unknown> & { status: string };

export type Field = {
  key: string;
  label: string;
  type?: "number" | "date" | "textarea";
  required?: boolean;
};

export type Level = {
  title: string;
  noun: string;
  idKey: string;
  nameKey: string;
  fields: Field[];
  shown: string[]; // field keys (besides the name) shown as table columns
};
