import { useNavigate } from "react-router-dom";
import { useDispatch, useSelector } from "react-redux";
import { useGetGrievancesQuery, useGetNotificationsQuery } from "../services/api";
import { logout } from "../redux/authSlice";
import AccessibleButton from "../components/AccessibleButton";

/**
 * A secondary, visual/scannable view of the student's grievances and
 * notifications for sighted collaborators or quick reference — every
 * action here is also reachable purely by voice through the Agent page.
 */
export default function Dashboard() {
  const { data: grievances = [], isLoading } = useGetGrievancesQuery();
  const { data: notifications = [] } = useGetNotificationsQuery();
  const user = useSelector((s) => s.auth.user);
  const dispatch = useDispatch();
  const navigate = useNavigate();

  return (
    <main className="max-w-3xl mx-auto p-6">
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-2xl font-bold">Welcome, {user?.name}</h1>
        <AccessibleButton
          variant="secondary"
          ariaLabel="Log out"
          onClick={() => {
            dispatch(logout());
            navigate("/login");
          }}
        >
          Logout
        </AccessibleButton>
      </div>

      <section aria-labelledby="grievances-heading" className="mb-8">
        <h2 id="grievances-heading" className="text-xl font-semibold mb-2">Your grievances</h2>
        {isLoading && <p role="status">Loading…</p>}
        {!isLoading && grievances.length === 0 && <p className="p-4 bg-gray-50 rounded">You have not submitted any grievances yet.</p>}
        <table className="w-full border-collapse">
          <caption className="sr-only">List of your submitted grievances</caption>
          <thead>
            <tr className="text-left border-b">
              <th scope="col" className="py-2">ID</th>
              <th scope="col">Subject</th>
              <th scope="col">Priority</th>
              <th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>
            {grievances.map((g) => (
              <tr key={g.grievanceId} className="border-b">
                <td className="py-2">{g.grievanceId}</td>
                <td>{g.subject}</td>
                <td>{g.priority}</td>
                <td>{g.status === "SUBMITTED" ? "Pending Admin Approval" : g.status === "FORWARDED_TO_OFFICER" ? "Forwarded to Officer" : g.status.replace(/_/g, " ").toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase())}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section aria-labelledby="notifications-heading">
        <h2 id="notifications-heading" className="text-xl font-semibold mb-2">Notifications</h2>
        <ul>
          {notifications.map((n) => (
            <li key={n.notificationId} className={n.read ? "text-gray-500" : "font-semibold"}>
              {n.message}
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
