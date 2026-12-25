export default function Message({ title, children, action }) {
  return (
    <div className="message">
      <h2>{title}</h2>
      <p>{children}</p>
      {action}
    </div>
  );
}
