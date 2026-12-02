export function Barcode({
  value,
  height = 30,
}: {
  value: string;
  height?: number;
}) {
  const bits = value
    ? value
        .split("")
        .map((character) => parseInt(character, 16).toString(2).padStart(4, "0"))
        .join("")
    : "00000000000000000000000000000000";

  return (
    <div className="barcode" style={{ height }} aria-hidden="true">
      {bits.split("").map((bit, index) => (
        <span
          key={`${index}-${bit}`}
          className={bit === "1" ? "is-on" : undefined}
          style={{ flexGrow: index % 7 === 0 ? 2 : 1 }}
        />
      ))}
    </div>
  );
}
