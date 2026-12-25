import { useStatus } from "../hooks";

/** One line that says whether prices are being checked right now. */
export default function LiveStatus({ job, error, onRetry }) {
  const { data: status } = useStatus();
  if (error) {
    return (
      <p className="live" role="status">
        {error.message} {onRetry && <button type="button" className="link" onClick={onRetry}>Try again</button>}
      </p>
    );
  }
  if (!job || job.status === "failed") return null;
  if (job.status === "done") {
    return (
      <p className="live" role="status">
        {job.total ? "Prices checked with the stores." : "Prices are up to date."}
      </p>
    );
  }
  if (status && !status.worker_online) {
    return <p className="live" role="status">Showing saved prices. Live checks are paused because the scraper isn't running.</p>;
  }
  return (
    <p className="live" role="status">
      <span className="pulse" aria-hidden="true" />
      Checking stores{job.total ? ` (${job.done} of ${job.total})` : ""}…
    </p>
  );
}
