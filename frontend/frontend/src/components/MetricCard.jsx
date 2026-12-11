
export default function MetricCard({
  title,
  value,
  subtitle,
  icon: Icon,
}) {
  return (
    <div className="metric-card">
      <div className="metric-card-top">
        <span className="metric-card-title">{title}</span>

        {Icon && (
          <div className="metric-card-icon" aria-hidden="true">
            <Icon size={20} />
          </div>
        )}
      </div>

      <div className="metric-card-value">
        {value ?? "—"}
      </div>

      {subtitle && (
        <div className="metric-card-subtitle">
          {subtitle}
        </div>
      )}
    </div>
  );
}
