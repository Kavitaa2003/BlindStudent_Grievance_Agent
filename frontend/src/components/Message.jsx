const statusLabel = (status = "") => {
  if (status === "SUBMITTED") return "Pending Admin Approval";
  if (status === "FORWARDED_TO_OFFICER") return "Forwarded to Officer";
  return status.replace(/_/g, " ").toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
};

export default function Message({ role, text, action, data }) {
  const isAgent = role === "agent";
  const grievances = action === "get_my_grievances" && data?.ok && Array.isArray(data.grievances)
    ? data.grievances
    : null;
  return (
    <div
      className={`max-w-[80%] rounded-2xl px-4 py-2 mb-2 ${
        isAgent ? "bg-brand-50 text-brand-900 self-start" : "bg-brand-600 text-white self-end ml-auto"
      }`}
      role="group"
      aria-label={isAgent ? "Agent message" : "Your message"}
    >
      <p className="text-sm font-semibold mb-0.5">{isAgent ? "Agent" : "You"}</p>
      {grievances?.length > 0 ? (
        <>
          <h2 className="font-semibold mb-2">Your Grievances</h2>
          <p className="sr-only">{text}</p>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <caption className="sr-only">Your submitted grievances, current statuses, and submission types</caption>
              <thead>
                <tr className="border-b border-brand-200">
                  <th scope="col" className="p-2">Grievance ID</th>
                  <th scope="col" className="p-2">Grievance Name</th>
                  <th scope="col" className="p-2">Grievance Status</th>
                  <th scope="col" className="p-2">Submission Type</th>
                </tr>
              </thead>
              <tbody>
                {grievances.map((grievance) => (
                  <tr key={grievance.grievanceId} className="border-b border-brand-100">
                    <td className="p-2">{grievance.grievanceId}</td>
                    <td className="p-2">{grievance.subject}</td>
                    <td className="p-2">{statusLabel(grievance.status)}</td>
                    <td className="p-2">{grievance.isAnonymous ? "Anonymous" : "Identified"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <p className="whitespace-pre-wrap">{text}</p>
      )}
    </div>
  );
}
