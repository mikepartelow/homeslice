// Command backup-todoist saves a Todoist account's projects, sections, labels
// and active tasks to a Git repository, as JSON.
package main

import (
	"context"
	"flag"
	"fmt"
	"log/slog"
	"os"
	"os/signal"
	"syscall"

	"github.com/mikepartelow/homeslice/todoist/internal/backup"
	"github.com/mikepartelow/homeslice/todoist/internal/todoist"
)

func main() {
	output := flag.String("output", "", "write the backup to this `file` and don't touch Git")
	flag.Parse()

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	if err := run(ctx, *output); err != nil {
		slog.Error("backup failed", "error", err)
		os.Exit(1)
	}
}

func run(ctx context.Context, output string) error {
	token, err := requireEnv("TODOIST_TOKEN")
	if err != nil {
		return err
	}

	var repo *backup.Repo
	if output == "" {
		// Check the Git settings before spending time on Todoist.
		if repo, err = repoFromEnv(); err != nil {
			return err
		}
	}

	snapshot, err := todoist.NewClient(token).Snapshot(ctx)
	if err != nil {
		return err
	}
	content, err := snapshot.JSON()
	if err != nil {
		return err
	}
	counts := fmt.Sprintf("%d projects, %d tasks", len(snapshot.Projects), len(snapshot.ActiveTasks))

	if repo == nil {
		if err := os.WriteFile(output, content, 0o600); err != nil {
			return err
		}
		slog.Info("wrote backup; nothing was pushed", "file", output, "contents", counts)
		return nil
	}

	pushed, err := repo.Save(ctx, envOr("TODOIST_BACKUP_FILENAME", "backup.json"), content, counts)
	if err != nil {
		return err
	}
	slog.Info("backup succeeded", "contents", counts, "changed", pushed)
	return nil
}

func repoFromEnv() (*backup.Repo, error) {
	values := map[string]string{}
	for _, name := range []string{
		"GITHUB_BACKUP_GIT_CLONE_URL",
		"GITHUB_BACKUP_AUTHOR_NAME",
		"GITHUB_BACKUP_AUTHOR_EMAIL",
		"GITHUB_BACKUP_PRIVATE_KEY_PATH",
		"SSH_KNOWN_HOSTS",
	} {
		value, err := requireEnv(name)
		if err != nil {
			return nil, err
		}
		values[name] = value
	}
	auth, err := backup.SSHAuth(values["GITHUB_BACKUP_GIT_CLONE_URL"], values["GITHUB_BACKUP_PRIVATE_KEY_PATH"], values["SSH_KNOWN_HOSTS"])
	if err != nil {
		return nil, err
	}
	return &backup.Repo{
		URL:         values["GITHUB_BACKUP_GIT_CLONE_URL"],
		AuthorName:  values["GITHUB_BACKUP_AUTHOR_NAME"],
		AuthorEmail: values["GITHUB_BACKUP_AUTHOR_EMAIL"],
		Auth:        auth,
	}, nil
}

func requireEnv(name string) (string, error) {
	if value := os.Getenv(name); value != "" {
		return value, nil
	}
	return "", fmt.Errorf("%s is required", name)
}

func envOr(name, fallback string) string {
	if value := os.Getenv(name); value != "" {
		return value
	}
	return fallback
}
