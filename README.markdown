# Advanced RIPE IP Lookup Tool

A modular Python application for network analysis, providing tools for RIPE database lookup, Looking Glass queries, prefix availability monitoring, BGP RPKI auditing, and settings management.

## Features
- **RIPE Lookup**: Query RIPE database for IP address or range information.
- **Looking Glass**: Fetch routing information using the Looking Glass API.
- **Prefix Availability**: Monitor prefix availability with periodic updates and email alerts.
- **BGP RPKI Auditor**: Validate BGP routes against RPKI.
- **Settings**: Configure email notifications and other settings.

## Installation
1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd ripe-v9.1-fixed
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the application:
   ```bash
   python main.py
   ```

## Project Structure
```
ripe-v9.1-fixed/
├── main.py                    # Main application entry point
├── components/                # Tab-specific UI components
│   ├── ripe_lookup.py
│   ├── looking_glass.py
│   ├── prefix_availability.py
│   ├── bgp_rpki_auditor.py
│   ├── settings.py
│   ├── about.py
├── models/                    # Data models
│   ├── route_item.py
├── utils/                     # Utility functions
│   ├── network.py
│   ├── parser.py
│   ├── validator.py
│   ├── config.py
│   ├── helpers.py
├── requirements.txt           # Project dependencies
└── README.md                  # Project documentation
```

## Requirements
- Python 3.7+
- Dependencies listed in `requirements.txt`

## Usage
- Launch the application with `python main.py`.
- Navigate through tabs to perform network queries and manage settings.
- Ensure internet connectivity for API calls and SSH access for BGP auditing.

## Notes
- The application uses `prefixes.json` and `settings.json` for persistent data storage.
- Ensure proper credentials and network access for SSH and API functionalities.