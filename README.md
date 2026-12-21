# deskradar

live planes around you on an old school radar scope. python stdlib and one html file, no dependencies.

![the scope over new york](screenshot.png)

```
./server.py LAT LON
```

then open http://127.0.0.1:8000

- scroll to zoom, 5 to 100 nm
- click a plane for its type, heading, vertical rate and trail
- `--port` changes the port, `--host 0.0.0.0` opens it to other devices on your network

your coordinates are sent to [adsb.fi](https://adsb.fi/) to find nearby planes. their data is for personal, non-commercial use.
