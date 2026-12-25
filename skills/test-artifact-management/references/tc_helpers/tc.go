// Package tc records TC IDs from Go tests to a JSONL sidecar.
//
// Usage:
//
//	import "yourrepo/testkit/tc"
//
//	func TestLoginSuccess(t *testing.T) {
//	    tc.Mark(t, "TC-SY-001")
//	    // ... test body
//	}
//
//	func TestBulkImportPartialFailure(t *testing.T) {
//	    tc.Mark(t, "TC-SY-001", "TC-SY-002")
//	    // ... test body
//	}
//
// Each Mark call appends one JSONL line to test/results/tc-map.jsonl in the
// folder of the unit (configurable via TC_SIDECAR env). gen_report.py finds the
// test by its package and t.Name(). The Makefile test target should truncate
// the sidecar before running tests so deleted tests don't leave stale entries.
package tc

import (
	"encoding/json"
	"fmt"
	"os"
	"path"
	"path/filepath"
	"regexp"
	"strings"
	"sync"
	"testing"
)

var mu sync.Mutex

type link struct {
	test *testing.T
	id   string
}

// linked has the links of this run. A test that names a case again gets no second link:
// gen_report.py would take it for the link of another test with the same name.
var linked = map[link]bool{}

// Mark links the currently-running test to one or more TC IDs.
// Safe under t.Parallel(); does not fail the test on I/O error (logged via t.Logf).
//
// MUST be called before any t.Skip / t.Skipf / setup that may call t.Fatal —
// otherwise the sidecar entry is not written for that test.
//
// A helper of your project can call Mark too: it links the test that t belongs to.
func Mark(t *testing.T, ids ...string) {
	t.Helper()
	mu.Lock()
	defer mu.Unlock()
	var missing []string
	for _, id := range ids {
		id = strings.ReplaceAll(id, "_", "-") // for gen_report.py, TC_SY_001 is TC-SY-001
		if !linked[link{t, id}] {
			linked[link{t, id}] = true
			missing = append(missing, id)
		}
	}
	if len(missing) == 0 {
		return
	}
	strict := strictMode()
	fail := func(err error, what string) {
		// Mark the closure as a helper too, so t.Fatalf credits the test
		// callsite (the line that invoked tc.Mark), not tc.go.
		t.Helper()
		if strict {
			t.Fatalf("tc.Mark: %s: %v (TC_SIDECAR_STRICT=1)", what, err)
		}
		t.Logf("tc.Mark: %s: %v", what, err)
	}
	pkg, root, err := packagePath()
	if err != nil {
		fail(err, "no link recorded")
		return
	}
	path, err := sidecarPath()
	if err != nil {
		fail(err, "no link recorded")
		return
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		fail(err, "mkdir "+filepath.Dir(path))
		return
	}
	f, err := os.OpenFile(path, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		fail(err, "open "+path)
		return
	}
	defer f.Close()
	entry := map[string]any{"test": pkg + "::" + t.Name(), "root": root, "tc_ids": missing}
	line, err := json.Marshal(entry)
	if err != nil {
		fail(err, "marshal")
		return
	}
	if _, err := f.Write(append(line, '\n')); err != nil {
		fail(err, "write "+path)
	}
}

// startFolder is the folder of the package: `go test` starts its tests there.
// It is read here because a test can change the working directory.
var startFolder, _ = os.Getwd()

var comment = regexp.MustCompile(`//.*`)

// Go takes the path of the module bare or in double quotes, and also in a block with brackets.
// It refuses backquotes, single quotes, and a closing bracket on the line of the path.
var moduleLine = regexp.MustCompile(`(?m)^\s*module[\s("]+([^\s"]+)`)

// packagePath returns the path of the package under test, as `go test` prints it, and the
// folder of its module. The names on the call stack are no help: for a test in the package
// auth_test they say auth_test, and in a helper of the project they name the helper.
func packagePath() (string, string, error) {
	for dir := startFolder; ; dir = filepath.Dir(dir) {
		if file, err := os.ReadFile(filepath.Join(dir, "go.mod")); err == nil {
			module := moduleLine.FindSubmatch(comment.ReplaceAll(file, nil))
			if module == nil {
				return "", "", fmt.Errorf("%s has no module line", filepath.Join(dir, "go.mod"))
			}
			folder, err := filepath.Rel(dir, startFolder)
			return path.Join(string(module[1]), filepath.ToSlash(folder)), dir, err
		}
		if dir == filepath.Dir(dir) {
			return "", "", fmt.Errorf("neither %s nor a folder above it has a go.mod, "+
				"so the package of this test is not known", startFolder)
		}
	}
}

// sidecarPath returns the file that gen_report.py reads. A relative path starts
// in the folder of the unit. That is the nearest folder that has
// test/.report-config.json, going up from startFolder.
func sidecarPath() (string, error) {
	path := os.Getenv("TC_SIDECAR")
	if path == "" {
		path = "test/results/tc-map.jsonl"
	}
	if filepath.IsAbs(path) {
		return path, nil
	}
	for dir := startFolder; ; dir = filepath.Dir(dir) {
		if _, err := os.Stat(filepath.Join(dir, "test/.report-config.json")); err == nil {
			return filepath.Join(dir, path), nil
		}
		if dir == filepath.Dir(dir) {
			return "", fmt.Errorf("neither %s nor a folder above it has test/.report-config.json; "+
				"if the config of this unit is elsewhere, set TC_SIDECAR to an absolute path", startFolder)
		}
	}
}

// strictMode returns true when TC_SIDECAR_STRICT=1|true|yes — sidecar write
// failures become test failures instead of best-effort log lines.
func strictMode() bool {
	v := strings.ToLower(os.Getenv("TC_SIDECAR_STRICT"))
	return v == "1" || v == "true" || v == "yes"
}
