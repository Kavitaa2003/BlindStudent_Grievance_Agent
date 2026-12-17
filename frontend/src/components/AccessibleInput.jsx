export default function AccessibleInput({ id, label, value, onChange, type = "text", error, ...rest }) {
  const describedBy = error ? `${id}-error` : undefined;
  return (
    <div className="mb-4">
      <label htmlFor={id} className="block mb-1 font-medium">
        {label}
      </label>
      <input
        id={id}
        type={type}
        value={value}
        onChange={onChange}
        aria-invalid={!!error}
        aria-describedby={describedBy}
        className="w-full border border-gray-400 rounded-lg px-3 py-2 focus-visible:outline-4"
        {...rest}
      />
      {error && (
        <p id={`${id}-error`} role="alert" className="text-red-600 mt-1">
          {error}
        </p>
      )}
    </div>
  );
}
