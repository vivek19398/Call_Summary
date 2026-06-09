"""Flask entry point for the Brightbeam call summarisation tool."""

from src.app import create_app

app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
