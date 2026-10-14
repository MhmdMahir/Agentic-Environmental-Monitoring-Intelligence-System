export type UserRow = {
  name: string;
  email?: string;
  role: string;
  features: string[];
  suspended: boolean;
  isAdmin: boolean;
};

export type UsersData = {
  features: string[];
  roles: string[];
  users: UserRow[];
  canEdit: boolean; // false = read-only (has the "users" feature but is not an admin)
};

export type NewUser = { email: string; name: string; role: string };
