
from pathlib import Path
import subprocess
import sys
from datetime import datetime
import argparse

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
LOG_DIR = OUTPUT_DIR / "logs"

PIPELINE_STEPS = [
    ("Extract and standardize", "clean_data.py"),
    ("Validate and deduplicate", "validate_data.py"),
    ("Score and route leads", "score_and_route.py"),
    ("Build SQLite warehouse", "build_warehouse.py"),
    ("Run SQL analytics", "run_analytics.py"),
]


def main():
    parser = argparse.ArgumentParser(
        description="CRM Lifecycle ETL Pipeline"
    )

    parser.add_argument(
        "--as-of-date",
        default="2026-11-16",
        help="Reference date in YYYY-MM-DD format"
    )

    args = parser.parse_args()

    # Validate the supplied date.
    from datetime import date

    try:
        date.fromisoformat(args.as_of_date)
    except ValueError:
        parser.error("Invalid date. Use YYYY-MM-DD format.")

    reference_date = args.as_of_date

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = LOG_DIR / f"pipeline_{timestamp}.log"

    print("\nCRM LIFECYCLE ETL PIPELINE")
    print("=" * 45)
    print("Reference date:", reference_date)

    with open(log_path, "w", encoding="utf-8") as log_file:

        log_file.write("CRM LIFECYCLE ETL PIPELINE\n")
        log_file.write(f"Reference date: {reference_date}\n\n")

        for step_number, (step_name, script_name) in enumerate(
            PIPELINE_STEPS, start=1
        ):
            script_path = BASE_DIR / "src" / script_name

            print(f"\n[{step_number}/{len(PIPELINE_STEPS)}] {step_name}")
            print("-" * 45)

            command = [sys.executable, str(script_path)]

            if script_name in ["clean_data.py", "score_and_route.py"]:
                command.extend([
                    "--as-of-date",
                    reference_date
                ])

            result = subprocess.run(
                command,
                cwd=BASE_DIR,
                capture_output=True,
                text=True
            )

            log_file.write(f"\nSTEP: {step_name}\n")
            log_file.write("=" * 45 + "\n")
            log_file.write(result.stdout)

            if result.stderr:
                log_file.write("\nERROR OUTPUT:\n")
                log_file.write(result.stderr)

            print(result.stdout, end="")

            if result.returncode != 0:
                print(f"\nFAILED: {step_name}")
                print(result.stderr)

                log_file.write(
                    f"\nPIPELINE FAILED at step: {step_name}\n"
                )

                raise SystemExit(result.returncode)

            print(f"\nSUCCESS: {step_name}")

        log_file.write("\nPIPELINE COMPLETED SUCCESSFULLY\n")

    print("\n" + "=" * 45)
    print("PIPELINE COMPLETED SUCCESSFULLY")
    print("Log file:", log_path)
    print("=" * 45)


if __name__ == "__main__":
    main()
