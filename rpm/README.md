# RPM packages

The packages built from this repository are kept here, so that the app can be
installed without a package repository:

```sh
sudo dnf install ./rpm/net.codelogistics.webapps-0.5.7-3.fc45.noarch.rpm
```

| File | What it is |
| --- | --- |
| `net.codelogistics.webapps-0.5.7-3.fc45.noarch.rpm` | The package to install. |
| `net.codelogistics.webapps-0.5.7-3.fc45.src.rpm` | The source package the binary one was built from. |

The packages are built from the `main` branch with the spec file in the root of
the repository:

```sh
meson dist --no-tests
rpmbuild -ba net.codelogistics.webapps.spec
```

The version of the packages follows the version of the app in `meson.build`,
and the release in the spec file. A new build replaces the files here, so the
older ones are removed when the version changes.
