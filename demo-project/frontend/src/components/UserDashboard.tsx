import React, { useEffect, useState } from "react";
import { DemoUserLoyalty, DemoUserSummary, fetchDemoUserLoyalty, fetchDemoUsers } from "../api/usersApi";

export function UserDashboard() {
  const [users, setUsers] = useState<DemoUserSummary[]>([]);
  const [selected, setSelected] = useState<DemoUserLoyalty | null>(null);

  useEffect(() => {
    fetchDemoUsers().then(setUsers);
  }, []);

  const loadProfile = async (id: number) => {
    const profile = await fetchDemoUserLoyalty(id);
    setSelected(profile);
  };

  return (
    <div>
      <h2>PulseLedger Customers</h2>
      <ul>
        {users.map((u) => (
          <li key={u.id}>
            <button onClick={() => loadProfile(u.id)}>
              {u.display_name} ({u.tier})
            </button>
          </li>
        ))}
      </ul>
      {selected && (
        <div>
          <h3>{selected.display_name}</h3>
          <p>Average order value: ${selected.average_order_value}</p>
        </div>
      )}
    </div>
  );
}
