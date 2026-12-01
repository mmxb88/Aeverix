package core

import "fmt"

// parseNativeObjectSchema parses a standalone experimental type declaration.
// It does not enable object expressions in the program parser or VM.
// Grammar: object = '{' { identifier ':' (object | 'int' | 'bool' | 'string') ';' } '}'.
// ASCII whitespace is permitted between tokens; comments are not accepted.
func parseNativeObjectSchema(src string) (*nativeObjectSchema, error) {
	if len(src) > maxObjectBytes {
		return nil, fmt.Errorf("object schema source limit")
	}
	p := objectSchemaReader{src: src}
	s, err := p.object(1)
	if err != nil {
		return nil, err
	}
	p.space()
	if p.pos != len(src) {
		return nil, p.fail("unexpected trailing input")
	}
	return s, nil
}

type objectSchemaReader struct {
	src        string
	pos, nodes int
}

func (p *objectSchemaReader) fail(reason string) error {
	return fmt.Errorf("object schema at byte %d: %s", p.pos, reason)
}

func (p *objectSchemaReader) space() {
	for p.pos < len(p.src) {
		switch p.src[p.pos] {
		case ' ', '\t', '\r', '\n':
			p.pos++
		default:
			return
		}
	}
}

func (p *objectSchemaReader) take(c byte) bool {
	p.space()
	if p.pos == len(p.src) || p.src[p.pos] != c {
		return false
	}
	p.pos++
	return true
}

func (p *objectSchemaReader) ident() (string, error) {
	p.space()
	start := p.pos
	for p.pos < len(p.src) {
		c := p.src[p.pos]
		if !(c >= 'a' && c <= 'z' || c >= 'A' && c <= 'Z' || c >= '0' && c <= '9' || c == '_') {
			break
		}
		p.pos++
		if p.pos-start > 64 {
			return "", p.fail("identifier length limit")
		}
	}
	name := p.src[start:p.pos]
	if !objectFieldName(name) {
		return "", p.fail("invalid identifier")
	}
	return name, nil
}

func (p *objectSchemaReader) node() bool {
	if p.nodes >= maxObjectNodes {
		return false
	}
	p.nodes++
	return true
}

func (p *objectSchemaReader) object(depth int) (*nativeObjectSchema, error) {
	if depth > maxObjectDepth || !p.node() {
		return nil, p.fail("schema depth or node limit")
	}
	if !p.take('{') {
		return nil, p.fail("expected opening brace")
	}
	var fields [maxObjectFields]nativeObjectSchemaField
	n := 0
	for !p.take('}') {
		if n == len(fields) {
			return nil, p.fail("schema field limit")
		}
		name, err := p.ident()
		if err != nil {
			return nil, err
		}
		for _, prev := range fields[:n] {
			if prev.name == name {
				return nil, p.fail("duplicate field")
			}
		}
		if !p.take(':') {
			return nil, p.fail("expected colon")
		}
		f := nativeObjectSchemaField{name: name}
		p.space()
		if p.pos < len(p.src) && p.src[p.pos] == '{' {
			f.typ = "object"
			f.child, err = p.object(depth + 1)
			if err != nil {
				return nil, err
			}
		} else {
			f.typ, err = p.ident()
			if err != nil {
				return nil, err
			}
			if f.typ != "int" && f.typ != "bool" && f.typ != "string" {
				return nil, p.fail("unsupported field type")
			}
			if !p.node() {
				return nil, p.fail("schema node limit")
			}
		}
		if !p.take(';') {
			return nil, p.fail("expected semicolon")
		}
		fields[n] = f
		n++
	}
	return newNativeObjectSchema(fields[:n])
}
