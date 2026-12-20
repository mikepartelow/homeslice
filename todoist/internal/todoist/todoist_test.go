package todoist

import (
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

// serve returns a client for a fake API. Resources without an answer are empty.
func serve(t *testing.T, answers map[string]http.HandlerFunc) *Client {
	t.Helper()
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if got := r.Header.Get("Authorization"); got != "Bearer token" {
			t.Errorf("Authorization = %q", got)
		}
		if answer, ok := answers[strings.TrimPrefix(r.URL.Path, "/")]; ok {
			answer(w, r)
			return
		}
		_, _ = fmt.Fprint(w, `{"results": [], "next_cursor": null}`)
	}))
	t.Cleanup(server.Close)

	client := NewClient("token")
	client.baseURL = server.URL
	client.backoff = time.Millisecond
	return client
}

func reply(body string) http.HandlerFunc {
	return func(w http.ResponseWriter, _ *http.Request) { _, _ = fmt.Fprint(w, body) }
}

var inbox = reply(`{"results": [{"id": "1", "name": "Inbox"}], "next_cursor": null}`)

func TestSnapshotFollowsPagesSortsAndKeepsEveryField(t *testing.T) {
	client := serve(t, map[string]http.HandlerFunc{
		"projects": inbox,
		"tasks": func(w http.ResponseWriter, r *http.Request) {
			switch cursor := r.URL.Query().Get("cursor"); cursor {
			case "":
				reply(`{"results": [{"id": "b", "content": "R&D", "order": 12345678901234567890}], "next_cursor": "p/2"}`)(w, r)
			case "p/2":
				reply(`{"results": [{"id": "a", "due": {"date": "2026-01-01"}}], "next_cursor": null}`)(w, r)
			default:
				t.Errorf("cursor = %q", cursor)
			}
		},
	})

	snapshot, err := client.Snapshot(t.Context())
	if err != nil {
		t.Fatal(err)
	}
	got, err := snapshot.JSON()
	if err != nil {
		t.Fatal(err)
	}
	want := `{
  "projects": [
    {
      "id": "1",
      "name": "Inbox"
    }
  ],
  "sections": [],
  "labels": [],
  "active_tasks": [
    {
      "due": {
        "date": "2026-01-01"
      },
      "id": "a"
    },
    {
      "content": "R&D",
      "id": "b",
      "order": 12345678901234567890
    }
  ]
}
`
	if string(got) != want {
		t.Errorf("got:\n%s\nwant:\n%s", got, want)
	}
}

func TestSnapshotRetriesOnlyTemporaryFailures(t *testing.T) {
	for _, test := range []struct {
		status, failures, wantCalls int
		wantErr                     bool
	}{
		{http.StatusBadGateway, 1, 2, false},
		{http.StatusTooManyRequests, 3, 4, false},
		{http.StatusBadGateway, 99, 4, true},
		{http.StatusUnauthorized, 99, 1, true},
		{http.StatusGone, 99, 1, true},
	} {
		t.Run(fmt.Sprintf("%d fails %d times", test.status, test.failures), func(t *testing.T) {
			calls := 0
			client := serve(t, map[string]http.HandlerFunc{
				"projects": func(w http.ResponseWriter, r *http.Request) {
					if calls++; calls <= test.failures {
						w.WriteHeader(test.status)
						return
					}
					inbox(w, r)
				},
			})
			_, err := client.Snapshot(t.Context())
			if (err != nil) != test.wantErr || calls != test.wantCalls {
				t.Errorf("err = %v after %d calls, want error %v after %d", err, calls, test.wantErr, test.wantCalls)
			}
		})
	}
}

func TestSnapshotRefusesSuspiciousAnswers(t *testing.T) {
	for name, projects := range map[string]string{
		"no projects":     `{"results": [], "next_cursor": null}`,
		"no results list": `{"next_cursor": null}`,
		"not JSON":        `<html>`,
		"endless cursor":  `{"results": [], "next_cursor": "again"}`,
	} {
		t.Run(name, func(t *testing.T) {
			client := serve(t, map[string]http.HandlerFunc{"projects": reply(projects)})
			if _, err := client.Snapshot(t.Context()); err == nil {
				t.Error("want an error")
			}
		})
	}
}
