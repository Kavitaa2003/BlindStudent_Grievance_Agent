import { useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import { logout } from "../redux/authSlice";
import {
  useApproveGrievanceMutation,
  useGetGrievancesQuery,
  useGetOfficersQuery,
  useRejectGrievanceMutation,
  useUpdateGrievanceMutation,
} from "../services/api";
import AccessibleButton from "../components/AccessibleButton";

const statusLabel = (status = "") => {
  if (status === "SUBMITTED") return "Pending Admin Approval";
  if (status === "FORWARDED_TO_OFFICER") return "Forwarded to Officer";
  return status.replace(/_/g, " ").toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
};
const nextStatuses = {
  FORWARDED_TO_OFFICER: ["UNDER_REVIEW"],
  ACKNOWLEDGED: ["UNDER_REVIEW"],
  UNDER_REVIEW: ["IN_PROGRESS", "RESOLVED"],
  IN_PROGRESS: ["UNDER_REVIEW", "RESOLVED"],
  REOPENED: ["UNDER_REVIEW", "IN_PROGRESS"],
};

export default function RoleDashboard({ role }) {
  const { data: grievances = [], isLoading, error } = useGetGrievancesQuery();
  const { data: officers = [] } = useGetOfficersQuery(undefined, { skip: role !== "ADMIN" });
  const [approve, approval] = useApproveGrievanceMutation();
  const [reject, rejection] = useRejectGrievanceMutation();
  const [update, updateState] = useUpdateGrievanceMutation();
  const user = useSelector((state) => state.auth.user);
  const dispatch = useDispatch();
  const [assignments, setAssignments] = useState({});
  const [reasons, setReasons] = useState({});
  const [notes, setNotes] = useState({});
  const [selectedStatuses, setSelectedStatuses] = useState({});
  const [feedback, setFeedback] = useState("");
  const [actionError, setActionError] = useState("");

  const runAction = async (operation, successText) => {
    setActionError("");
    setFeedback("");
    try {
      await operation().unwrap();
      setFeedback(successText);
    } catch (err) {
      setActionError(err?.data?.detail || "The action could not be completed. Please reload and try again.");
    }
  };

  return (
    <main className="max-w-5xl mx-auto p-6">
      <header className="flex flex-wrap justify-between items-center gap-4 mb-6">
        <div>
          <h1 className="text-2xl font-bold">{role === "ADMIN" ? "Admin Dashboard" : "Officer Dashboard"}</h1>
          <p className="text-gray-600">Welcome, {user?.name}. Review and manage assigned grievance cases.</p>
        </div>
        <AccessibleButton variant="secondary" ariaLabel="Log out" onClick={() => dispatch(logout())}>Logout</AccessibleButton>
      </header>

      {feedback && <p role="status" className="p-3 mb-4 bg-green-50 text-green-800 rounded">{feedback}</p>}
      {(actionError || error) && <p role="alert" className="p-3 mb-4 bg-red-50 text-red-700 rounded">{actionError || error?.data?.detail || "Could not load grievances."}</p>}
      {isLoading && <p role="status">Loading grievances…</p>}
      {!isLoading && grievances.length === 0 && <p className="p-6 bg-gray-50 rounded">{role === "ADMIN" ? "No grievances are waiting for review." : "No grievances are assigned to you yet."}</p>}

      <section aria-label="Grievance records" className="space-y-4">
        {grievances.map((grievance) => {
          const canApprove = role === "ADMIN" && grievance.status === "SUBMITTED";
          const choices = nextStatuses[grievance.status] || [];
          const assignedOfficer = officers.find((officer) => officer.userId === grievance.assignedOfficer);
          return (
            <article key={grievance.grievanceId} className="border rounded-lg p-4 shadow-sm">
              <div className="flex flex-wrap justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold">{grievance.subject}</h2>
                  <p className="text-sm text-gray-600">{grievance.grievanceId} · {grievance.category} · {grievance.priority}</p>
                </div>
                <span className="self-start rounded bg-blue-50 px-3 py-1 font-medium">{statusLabel(grievance.status)}</span>
              </div>
              {grievance.isAnonymous && (
                <p className="mt-2 inline-flex rounded bg-purple-50 px-3 py-1 text-sm font-semibold text-purple-800">
                  Anonymous Submission
                </p>
              )}
              <p className="mt-3 whitespace-pre-wrap">{grievance.description}</p>
              <dl className="mt-3 grid gap-1 text-sm sm:grid-cols-2">
                <div><dt className="inline font-semibold">Submitted: </dt><dd className="inline">{grievance.createdAt ? new Date(grievance.createdAt).toLocaleString() : "Unknown"}</dd></div>
                {role === "ADMIN" && !grievance.isAnonymous && (
                  <div><dt className="inline font-semibold">Student: </dt><dd className="inline">{grievance.student?.name || "Student details unavailable"}{grievance.student?.email ? ` (${grievance.student.email})` : ""}</dd></div>
                )}
                <div><dt className="inline font-semibold">Department: </dt><dd className="inline">{grievance.department || "Not specified"}</dd></div>
                <div><dt className="inline font-semibold">Assigned officer: </dt><dd className="inline">{assignedOfficer?.name || grievance.assignedOfficer || "Not assigned"}</dd></div>
              </dl>

              {grievance.rejectionReason && <p className="mt-3"><strong>Rejection reason:</strong> {grievance.rejectionReason}</p>}
              {grievance.resolutionNotes && <p className="mt-3"><strong>Officer notes:</strong> {grievance.resolutionNotes}</p>}

              {canApprove && (
                <div className="mt-4 border-t pt-4 space-y-3">
                  <label className="block font-medium" htmlFor={`officer-${grievance.grievanceId}`}>Assign to officer</label>
                  <select id={`officer-${grievance.grievanceId}`} className="border rounded p-2" value={assignments[grievance.grievanceId] || ""}
                    onChange={(event) => setAssignments({ ...assignments, [grievance.grievanceId]: event.target.value })}>
                    <option value="">Select an officer</option>
                    {officers.map((officer) => <option key={officer.userId} value={officer.userId}>{officer.name} — {officer.department || officer.email}</option>)}
                  </select>
                  <div className="flex flex-wrap gap-2">
                    <AccessibleButton disabled={!assignments[grievance.grievanceId] || approval.isLoading || officers.length === 0}
                      onClick={() => runAction(() => approve({ id: grievance.grievanceId, officer_id: assignments[grievance.grievanceId] }), `${grievance.grievanceId} approved and assigned.`)}>
                      Approve and assign
                    </AccessibleButton>
                    <input className="border rounded p-2" aria-label={`Rejection reason for ${grievance.grievanceId}`} placeholder="Reason for rejection" minLength={3}
                      value={reasons[grievance.grievanceId] || ""} onChange={(event) => setReasons({ ...reasons, [grievance.grievanceId]: event.target.value })} />
                    <AccessibleButton variant="secondary" disabled={(reasons[grievance.grievanceId] || "").trim().length < 3 || rejection.isLoading}
                      onClick={() => runAction(() => reject({ id: grievance.grievanceId, reason: reasons[grievance.grievanceId].trim() }), `${grievance.grievanceId} rejected with a recorded reason.`)}>
                      Reject
                    </AccessibleButton>
                  </div>
                </div>
              )}

              {role === "OFFICER" && choices.length > 0 && (
                <div className="mt-4 border-t pt-4 space-y-3">
                  <label className="block font-medium" htmlFor={`notes-${grievance.grievanceId}`}>Resolution / case notes</label>
                  <textarea id={`notes-${grievance.grievanceId}`} className="w-full border rounded p-2" rows="2" maxLength="5000"
                    value={notes[grievance.grievanceId] ?? grievance.resolutionNotes ?? ""}
                    onChange={(event) => setNotes({ ...notes, [grievance.grievanceId]: event.target.value })} />
                  <div className="flex flex-wrap gap-2">
                      <select className="border rounded p-2" aria-label={`Next status for ${grievance.grievanceId}`} value={selectedStatuses[grievance.grievanceId] || ""}
                        onChange={(event) => setSelectedStatuses({ ...selectedStatuses, [grievance.grievanceId]: event.target.value })}>
                      <option value="" disabled>Select next status</option>
                      {choices.map((status) => <option key={status} value={status}>{statusLabel(status)}</option>)}
                    </select>
                      <AccessibleButton disabled={!selectedStatuses[grievance.grievanceId] || updateState.isLoading}
                        onClick={() => {
                          const chosen = selectedStatuses[grievance.grievanceId];
                          if (!choices.includes(chosen)) return;
                          runAction(() => update({ id: grievance.grievanceId, status: chosen, resolutionNotes: notes[grievance.grievanceId] ?? grievance.resolutionNotes ?? "" }), `${grievance.grievanceId} updated to ${statusLabel(chosen)}.`);
                        }}>
                        Save status
                      </AccessibleButton>
                  </div>
                </div>
              )}

              {grievance.statusHistory?.length > 0 && (
                <details className="mt-4">
                  <summary className="cursor-pointer font-medium">Status history</summary>
                  <ol className="list-decimal pl-6 mt-2 space-y-1">
                    {grievance.statusHistory.map((entry, index) => <li key={`${entry.changedAt}-${index}`}>{statusLabel(entry.status)} — {entry.note || "Status updated"} ({entry.changedAt ? new Date(entry.changedAt).toLocaleString() : ""})</li>)}
                  </ol>
                </details>
              )}
              {grievance.responses?.length > 0 && (
                <details className="mt-3">
                  <summary className="cursor-pointer font-medium">Conversation and remarks</summary>
                  <ul className="mt-2 space-y-2">{grievance.responses.map((response, index) => <li key={`${response.createdAt}-${index}`}><strong>{response.responderRole}:</strong> {response.text}</li>)}</ul>
                </details>
              )}
            </article>
          );
        })}
      </section>
    </main>
  );
}
