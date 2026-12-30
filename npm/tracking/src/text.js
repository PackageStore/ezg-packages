// Chuẩn hoá chuỗi — phải ra kết quả giống hệt TrackingText.cs (com.ezg.tracking).
export const PARAM_MAX_LENGTH = 100;

export const truncate = text => (text.length > PARAM_MAX_LENGTH ? text.slice(0, PARAM_MAX_LENGTH) : text);

/** RemoveAdsPack → remove_ads_pack, "Button (1)" → button_1; ký tự ngoài a-z 0-9 thành dấu gạch dưới. */
export function toSnake(text) {
  if (text == null) return '';
  const s = String(text).trim()
    .replace(/([a-z0-9])([A-Z])/g, '$1_$2')
    .replace(/([A-Z])([A-Z][a-z])/g, '$1_$2')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '');
  return truncate(s);
}
