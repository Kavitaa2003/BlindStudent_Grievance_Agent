export default function AccessibleButton({ children, onClick, ariaLabel, variant = "primary", disabled, type = "button", ...rest }) {
  const base = "px-4 py-2 rounded-lg font-medium focus-visible:outline-4 transition-colors disabled:opacity-50 disabled:cursor-not-allowed";
  const variants = {
    primary: "bg-brand-600 text-white hover:bg-brand-700",
    secondary: "bg-gray-200 text-gray-900 hover:bg-gray-300",
    danger: "bg-red-600 text-white hover:bg-red-700",
  };
  return (
    <button
      type={type}
      onClick={onClick}
      aria-label={ariaLabel}
      disabled={disabled}
      className={`${base} ${variants[variant] || variants.primary}`}
      {...rest}
    >
      {children}
    </button>
  );
}
