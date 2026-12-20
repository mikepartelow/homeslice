// Package todoist reads an account through Todoist's API v1.
package todoist

import (
	"bytes"
	"cmp"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"slices"
	"time"
)

const (
	defaultBaseURL = "https://api.todoist.com/api/v1"
	pageSize       = "200" // the most the API allows
	attempts       = 4
)

// An Object is kept exactly as Todoist sent it, so fields added later are
// backed up too.
type Object = map[string]any

// A Snapshot is everything the backup keeps.
type Snapshot struct {
	Projects    []Object `json:"projects"`
	Sections    []Object `json:"sections"`
	Labels      []Object `json:"labels"`
	ActiveTasks []Object `json:"active_tasks"`
}

// JSON returns the snapshot in a stable order, so a diff shows only what changed.
func (s *Snapshot) JSON() ([]byte, error) {
	var out bytes.Buffer
	encoder := json.NewEncoder(&out)
	encoder.SetEscapeHTML(false)
	encoder.SetIndent("", "  ")
	err := encoder.Encode(s)
	return out.Bytes(), err
}

// A Client reads one account.
type Client struct {
	token   string
	baseURL string
	http    *http.Client
	backoff time.Duration
}

// NewClient returns a client for the account that owns the token.
func NewClient(token string) *Client {
	return &Client{
		token:   token,
		baseURL: defaultBaseURL,
		http:    &http.Client{Timeout: 30 * time.Second},
		backoff: 2 * time.Second,
	}
}

// Snapshot reads the whole account, or fails. It never returns part of one.
func (c *Client) Snapshot(ctx context.Context) (*Snapshot, error) {
	var s Snapshot
	for _, part := range []struct {
		resource string
		into     *[]Object
	}{
		{"projects", &s.Projects},
		{"sections", &s.Sections},
		{"labels", &s.Labels},
		{"tasks", &s.ActiveTasks},
	} {
		objects, err := c.list(ctx, part.resource)
		if err != nil {
			return nil, fmt.Errorf("reading %s: %w", part.resource, err)
		}
		*part.into = objects
	}
	if len(s.Projects) == 0 {
		return nil, errors.New("todoist returned no projects, but every account has an inbox")
	}
	return &s, nil
}

// list follows the cursor through every page, then sorts by ID.
func (c *Client) list(ctx context.Context, resource string) ([]Object, error) {
	objects := []Object{}
	cursor := ""
	for {
		page, err := c.page(ctx, resource, cursor)
		if err != nil {
			return nil, err
		}
		objects = append(objects, *page.Results...)
		if page.NextCursor == "" {
			break
		}
		if page.NextCursor == cursor {
			return nil, errors.New("the same page came back twice")
		}
		cursor = page.NextCursor
	}
	slices.SortFunc(objects, func(a, b Object) int {
		return cmp.Compare(fmt.Sprint(a["id"]), fmt.Sprint(b["id"]))
	})
	return objects, nil
}

type page struct {
	Results    *[]Object `json:"results"`
	NextCursor string    `json:"next_cursor"`
}

// page reads one page, and tries again when the failure looks temporary.
func (c *Client) page(ctx context.Context, resource, cursor string) (*page, error) {
	for attempt := 1; ; attempt++ {
		result, err := c.get(ctx, resource, cursor)
		var status statusError
		permanent := errors.As(err, &status) && status != http.StatusTooManyRequests && status < 500
		if err == nil || permanent || attempt == attempts {
			return result, err
		}
		select {
		case <-ctx.Done():
			return nil, ctx.Err()
		case <-time.After(c.backoff << (attempt - 1)):
		}
	}
}

type statusError int

func (s statusError) Error() string {
	return fmt.Sprintf("todoist answered %d %s", int(s), http.StatusText(int(s)))
}

func (c *Client) get(ctx context.Context, resource, cursor string) (*page, error) {
	query := url.Values{"limit": {pageSize}}
	if cursor != "" {
		query.Set("cursor", cursor)
	}
	request, err := http.NewRequestWithContext(ctx, http.MethodGet, c.baseURL+"/"+resource+"?"+query.Encode(), nil)
	if err != nil {
		return nil, err
	}
	request.Header.Set("Authorization", "Bearer "+c.token)

	response, err := c.http.Do(request)
	if err != nil {
		return nil, err
	}
	defer func() { _ = response.Body.Close() }()
	if response.StatusCode != http.StatusOK {
		_, _ = io.Copy(io.Discard, io.LimitReader(response.Body, 1<<20))
		return nil, statusError(response.StatusCode)
	}

	var result page
	decoder := json.NewDecoder(response.Body)
	decoder.UseNumber() // keep numbers as they were written
	if err := decoder.Decode(&result); err != nil {
		return nil, fmt.Errorf("decoding: %w", err)
	}
	if result.Results == nil {
		return nil, errors.New("the answer has no results list")
	}
	return &result, nil
}
