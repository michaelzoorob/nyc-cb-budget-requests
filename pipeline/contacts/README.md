# Contacts for follow-up letters

The dashboard's Draft letter button addresses follow-up letters with these files.

| File | What it holds | Source |
| --- | --- | --- |
| `board_council_districts.csv` | For each community board, the council districts covering at least 1% of its land area, with that share | DCP's community district and city council district boundaries (Bytes of the Big Apple), overlaid by `build_contacts.py` |
| `council_members.csv` | Each council district's member, salutation, email and page | council.nyc.gov/districts, parsed by `build_contacts.py` |
| `borough_presidents.csv` | Each Borough President and the office's public email, contact form and phone | The Borough Presidents' official websites |
| `agency_contacts.csv` | For each agency, its head and the public channels a community board can use, including borough offices. It also covers the state agencies, authorities and mayoral offices that responses most often point boards to, such as NYS DOT's New York City region and the Battery Park City Authority | OMB's Register, agencies' official websites and the contacts agencies name in their budget responses |

Run `python3 build_contacts.py` after a council election or redistricting. It rewrites the first two files.

The other two files are curated by hand. Every row gives the page it came from (`source_url`) and a short excerpt from that page (`evidence`). An email address appears only if an official page, the agency's own budget response or OMB's Register publishes it. Two exceptions, for addresses OMB's Register misprints, are explained below.

The best source is OMB's Register of Community Board Budget Requests, the printed one that community boards post as a PDF. Its "Agency Contacts" pages name the person at each agency who handles community board requests. Those people come before a commissioner's web form, a press office or a public hotline. OMB carries the list over from year to year and it has errors, so an address its page cuts off or misprints is taken from a source that prints it whole, such as an earlier year's list, or left out.

| Column | What it means |
| --- | --- |
| `role` | The agency head (`head`), a citywide liaison (`liaison`), a borough office (`borough`), a press office (`press`), a single facility or one of several liaisons (`facility`) |
| `boards` | The boards an office serves. Other boards don't see it, unless its role is `facility` |
| `requests` | `Capital` or `Expense` when an agency has a contact for each |

An office with an email or a contact form is pre-selected in this order: an office listed for the board, the office for the board's borough, the first citywide liaison in the file, the head. A press office is pre-selected only when it is a body's one published channel. The letter panel lists every other office for the viewer to add.

The School Construction Authority's liaisons serve school districts. A Queens or Brooklyn board is matched to the liaison whose school districts cover most of its land, of the districts that have a liaison. The panel lists the other liaison too, for a school in the rest of the board. The Authority names no liaison for school districts 13, 14 and 15, so Brooklyn CB1, CB2, CB6 and CB7 write to its Intergovernmental Affairs office.

`council_members.csv` and `agency_contacts.csv` were checked against their source pages on December 24, 2026. The Register's contacts for Parks, Aging, Health, Youth and Community Development, Fire, Cultural Affairs, Children's Services, Health + Hospitals, the three library systems and NYC Transit were added that day. The Department of Buildings' page gives its liaison for Queens CB7, CB8 and CB10 to CB14 an email that appears to be someone else's, so letters from those boards go to its other Queens liaisons. Names change often, so check these files again before a season of letters.

These contacts were found later that day, for offices that had no email:

| Office | Contact | How sure |
| --- | --- | --- |
| Sanitation | Stephen Caruso | OMB's Register names Caruso and cuts the address off. Norwood News printed it whole in 2022, and Manhattan CB4 thanked Caruso for attending a meeting in November 2025. |
| Parks, Manhattan | Steve Simon | The address is on Parks' website (2024). Parks' Capital Project Tracker named Simon as its Manhattan liaison in December 2026. |
| Parks, Queens | Meira Berkower | The address is in Queens CB4's 2016 newsletter. The tracker named Berkower as its Queens liaison in December 2026. |
| Economic Development Corporation, Queens | Angie Espino | Good. EDC's Downtown Far Rockaway page prints the name, title and address, and QNS reports Espino presenting for EDC to Queens CB2 in November 2026. |
| Economic Development Corporation, all boroughs but Queens | Gigi Li | Less sure. OMB's Register prints the address at `edu.nyc`, which does not exist, so the domain is corrected to EDC's own, `edc.nyc`. Two of the other three people it lists have left. |
| Parks, Brooklyn | James Morris | Listed but not pre-selected. The tracker names Morris as its Brooklyn liaison, but the address comes from 2018 events in Manhattan and may be another James Morris's. |

No email was found for the Parks office in the Bronx. The tracker's liaison there is Katerine Borrome. Bronx and Brooklyn letters go to the Parks contact in OMB's Register.

Of the 761 requests whose responses point to another agency or public body, 739 go to a body with an email or contact form on file. The rest name bodies that come up once or twice, or that publish no contact.

A letter to a Council Member goes by default to the member whose district holds the request's site, when `locate_requests.py` found it. Otherwise it goes to the members whose districts cover at least 10% of the board's land area. The letter panel lists the others, so a request in a small part of the board can reach the right member. A letter about funding goes to the Borough President's budget office when that office publishes an email or form. Other letters go to the Borough President.

A board can add its own contact for an agency in the letter panel. It is saved only in the viewer's browser.
