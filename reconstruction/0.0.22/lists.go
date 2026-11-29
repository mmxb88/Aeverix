package core

import (
	"strconv"
	"strings"
)

const MaxListLength = 256
const MaxListElements = 4096
const MaxListDataBytes = MaxListElements * 8

// intList is private: no language mutation or host-visible slice is exposed.
// Each construction copies checked int64 arguments. Aliases share immutable data.
type intList []int64

func isList(v any) bool { _, ok := v.(intList); return ok }
func (xs intList) String() string {
	var b strings.Builder
	b.WriteByte('[')
	for i, x := range xs {
		if i > 0 {
			b.WriteString(", ")
		}
		b.WriteString(strconv.FormatInt(x, 10))
	}
	b.WriteByte(']')
	return b.String()
}
