# Third-party resources

Public CSS and fonts needed by the migrated pages are kept under backend/src/main/resources/static. Their upstream notices and the supplied font licence files are retained.

| Asset | Upstream | Licence |
| --- | --- | --- |
| Bootstrap (CSS 4.2.1 and 5.1.3) | https://github.com/twbs/bootstrap | MIT |
| Tempus Dominus Bootstrap 4 CSS | https://github.com/tempusdominus/bootstrap-4 | MIT |
| Font Awesome 4.7.0 fonts/CSS | https://fontawesome.com/v4/license/ | Fonts: SIL OFL 1.1; CSS: MIT |
| Inter | https://github.com/rsms/inter | SIL OFL 1.1, see inter-OFL.txt |
| IBM Plex Mono | https://github.com/IBM/plex | SIL OFL 1.1, see ibmplexmono-OFL.txt |
| Fraunces | https://github.com/undercasetype/Fraunces | SIL OFL 1.1, see fraunces-OFL.txt |

Legacy third-party JavaScript is not copied into the Spring runtime. Fixture images under tests/fixtures are synthetic. Dependencies resolved by Maven and container package managers are not vendored as archives or images.
