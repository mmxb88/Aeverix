package corebridge

// A record has at most MaxRecordFields fields. Its private copied declaration
// is also its schema; no second map is needed. Empty type denotes absence.
func recordFieldType(fields []Field, name string) string {
	for _, f := range fields {
		if f.Name == name {
			return f.Type
		}
	}
	return ""
}

func validRecordFields(fields []Field) bool {
	if len(fields) == 0 || len(fields) > MaxRecordFields {
		return false
	}
	for i, f := range fields {
		if !fieldName(f.Name) || !typedType(f.Type) || recordFieldType(fields[:i], f.Name) != "" {
			return false
		}
	}
	return true
}
