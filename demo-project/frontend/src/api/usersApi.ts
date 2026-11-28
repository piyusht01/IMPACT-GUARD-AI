// Frontend API client for PulseLedger demo app.
// Depends on backend/routes/users.py response contract (`display_name`, `average_order_value`).

export interface DemoUserSummary {
  id: number;
  display_name: string;
  email: string;
  tier: string;
}

export interface DemoUserLoyalty extends DemoUserSummary {
  order_count: number;
  average_order_value: number;
}

export async function fetchDemoUsers(): Promise<DemoUserSummary[]> {
  const response = await fetch("/api/users");
  if (!response.ok) {
    throw new Error(`Failed to fetch users: ${response.status}`);
  }
  return response.json();
}

export async function fetchDemoUserLoyalty(userId: number): Promise<DemoUserLoyalty> {
  const response = await fetch(`/api/users/${userId}/loyalty`);
  if (!response.ok) {
    throw new Error(`Failed to fetch user loyalty: ${response.status}`);
  }
  return response.json();
}
