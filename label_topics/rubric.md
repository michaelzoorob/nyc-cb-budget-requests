# Assigning NYC community board budget requests to topics

Each record is one budget request that a New York City community board sent to the City. Give it the **one topic** below that best names what the request asks the City to fund or do.

A record has these fields.

- `board`: the community board, such as QCB2 (Queens Community Board 2).
- `agency`: the City agency the request is addressed to.
- `type`: Capital (building, buying or rebuilding something) or Expense (staff, programs, services).
- `category`: the City Planning category the request was filed under, when known.
- `title`: the board's title. In fiscal years before 2026 the title is only the category name, so read the explanation.
- `explanation`: the board's own words. Long ones are cut and end in "[...]".

## How to decide

- Decide on **what the money or action is for**. The agency and the category are strong evidence, but they are where you start, not the answer. A DOT request to rebuild a step street is Street reconstruction and repair. A DPR request to plant street trees is Street trees and forestry. An NYPD request for traffic agents is Traffic enforcement.
- When a request asks for several things, choose the topic of its main ask: usually the title, or the first or largest item in the explanation.
- A request that mentions a group (seniors, youth, immigrants, people with disabilities) while asking for something else takes the topic of that something else. A senior center is Seniors; affordable housing for seniors is Affordable housing; a playground near a senior center is Park repairs and upgrades.
- A study, plan or feasibility study takes the topic of what it studies. A traffic study is Traffic and pedestrian safety; a rezoning study is Land use, zoning and landmarks; a flooding study is Flooding and sewers.
- Accessibility goes with the facility (an accessible playground is Park repairs and upgrades; curb ramps are Street reconstruction and repair), except elevators, escalators and ramps at transit stations, which are Station accessibility.
- Choose the most specific topic that fits. Use `other` only when no topic fits at all.

## Topics

Use the id in the first column exactly.

### Health care and human services

| id | topic | covers |
| --- | --- | --- |
| health | Health care and hospitals | hospitals, clinics, H+H facilities, public health programs, chronic disease, vaccination, health inspections |
| mental | Mental health and substance use | mental health services and awareness, substance use, overdose prevention |
| food | Food access | food pantries, SNAP, emergency food, nutrition programs (senior meals go to Seniors) |
| seniors | Seniors | senior centers, home care, home-delivered meals, NORCs, case management and transportation for older adults (senior housing goes to Affordable housing) |
| homeless | Homelessness | shelters, street outreach, homelessness prevention, rental assistance vouchers that keep people housed |
| lowinc | Low-income and vulnerable New Yorkers | HRA benefits and cash assistance, domestic violence services, legal services, immigrant services, disability services, consumer protection |
| pests | Rats and pests | rats, rodents, mosquitoes, pest control |

### Youth, education and child welfare

| id | topic | covers |
| --- | --- | --- |
| seats | School seats and new schools | new schools, school additions or annexes, relieving overcrowding, more seats |
| schoolfix | School building repairs and upgrades | renovating or upgrading existing school buildings (HVAC, roofs, bathrooms, gyms, labs, school yards), school technology |
| schoolprog | School programs and staff | school staff (teachers, counselors, nurses), school programs and curricula, literacy, special education, school supplies |
| childcare | Child care and early childhood | child care, Head Start, 3-K and pre-K programs |
| afterschool | After-school and youth programs | after-school programs, Cornerstone and Beacon programs, youth centers and programs |
| youthjobs | Youth jobs and training | Summer Youth Employment, youth job training and internships |
| welfare | Foster care and child welfare | foster care, child welfare, family support and preventive services |

### Public safety and emergency services

| id | topic | covers |
| --- | --- | --- |
| police | Police officers, precincts and equipment | police officers, precinct houses, NYPD vehicles, equipment and facilities, school safety agents |
| cameras | Security cameras | NYPD surveillance or Argus cameras (cameras at NYCHA go to Public housing) |
| prevent | Crime and violence prevention programs | crime and violence prevention programs, community policing and police-community relations, community affairs, criminal justice programs |
| trafficenf | Traffic enforcement | NYPD traffic enforcement agents and traffic enforcement |
| fire | Fire, EMS and emergency management | firehouses, firefighters, EMS, fire trucks and ambulances, fire safety, emergency management |

### Core infrastructure, City services and resiliency

| id | topic | covers |
| --- | --- | --- |
| sanitation | Trash collection and cleanliness | garbage and recycling collection, litter baskets, street cleaning, illegal dumping and sanitation enforcement, composting, sanitation garages and trucks, snow removal |
| flooding | Flooding and sewers | sewers, catch basins, drainage, street flooding, green infrastructure, stormwater |
| water | Water mains and water quality | water mains, water quality and pressure, hydrants |
| air | Air quality, noise and odors | air quality, noise and odor complaints, pollution |
| coastal | Coastal protection and resiliency | seawalls, bulkheads, shoreline and coastal flood protection, resiliency to storms |

### Housing, economic development and land use

| id | topic | covers |
| --- | --- | --- |
| housing | Affordable housing | affordable housing creation and preservation, senior and supportive housing, tenant protection, HPD programs |
| nycha | Public housing (NYCHA) | NYCHA developments: repairs, maintenance, security, community facilities |
| codes | Building and housing code enforcement | building inspectors, code enforcement, illegal conversions, housing inspections |
| landuse | Land use, zoning and landmarks | zoning and land use studies, rezonings, planning, landmarks |
| business | Small business and commercial corridors | small businesses, commercial corridors, BIDs, storefronts, merchants, MWBE, industry programs, public markets |
| jobs | Jobs, job training and adult education | adult job training, workforce development, adult education, adult literacy and ESOL |

### Transportation and mobility

| id | topic | covers |
| --- | --- | --- |
| trafficsafety | Traffic and pedestrian safety | traffic calming, speed humps, signals, crosswalks, pedestrian safety, traffic studies, signage, crossing guards |
| streets | Street reconstruction and repair | street reconstruction, resurfacing, potholes, sidewalks (including sidewalks lifted by tree roots), curbs and ramps, bridges, step streets, retaining walls, medians |
| lights | Street lighting | street lights (park lighting goes to Park repairs and upgrades) |
| plazas | Plazas, greenways and streetscapes | pedestrian plazas, greenways, streetscapes, open streets |
| bikes | Bike lanes and shared mobility | bike lanes and bike paths (in parks too), Citi Bike, car share, scooters |
| congestion | Traffic congestion and parking | traffic congestion, parking, curb management |
| buses | Bus service | bus service, routes, Select Bus Service, bus stops and shelters, bus information signs |
| subways | Subway, rail and ferry service | subway stations and service, Staten Island Railway, commuter rail, ferries |
| access | Station accessibility (elevators and ramps) | elevators, escalators and other accessibility upgrades at transit stations |

### Parks, culture and community facilities

| id | topic | covers |
| --- | --- | --- |
| newparks | New parks and open space | new parks, expanding parks, acquiring land for open space, new playgrounds or park amenities where none exist |
| parkfix | Park repairs and upgrades | reconstructing or upgrading existing parks, playgrounds, fields, courts, comfort stations, pools, recreation centers, park lighting and park access |
| parkcare | Park maintenance, staff and safety | park maintenance, park workers and gardeners, Parks Enforcement Patrol, park cleanliness, maintenance equipment |
| parkprog | Park and recreation programs | park and recreation center programs, sports leagues, Urban Park Rangers |
| trees | Street trees and forestry | street trees, tree planting, pruning, stumps, forestry (sidewalks damaged by tree roots go to Street reconstruction and repair) |
| waterfront | Waterfront access and piers | waterfront access, piers, esplanades, boardwalks and promenades along the water (in parks too) |
| libraries | Libraries | library buildings, hours, programs and equipment |
| culture | Arts and culture | arts and culture, cultural organizations and facilities, public art, film and media |
| community | Community centers and facilities | community centers and other community facilities |
| boards | Community board staff and offices | community board staff, offices, equipment and budgets |
| other | Other City services | other City services that fit none of the above |

## Close calls

- **Parks.** `newparks` only when the park, playground or amenity does not exist yet. Rebuilding or upgrading an existing one is `parkfix`. Staff, cleaning and upkeep are `parkcare`. Programs and leagues are `parkprog`. Boardwalks, promenades and esplanades along the water are `waterfront`, even in a park. Bike paths are `bikes`, even in a park.
- **Schools.** New schools, additions and seats are `seats`. Work on an existing building, its yard or its technology is `schoolfix`. Staff, programs and supplies are `schoolprog`. After-school programs are `afterschool`, even when they run in a school.
- **Streets.** Rebuilding, resurfacing, sidewalks, curbs and bridges are `streets`. Calming, signals, crosswalks, signs and safety studies are `trafficsafety`. Street lights are `lights`. Parking and congestion are `congestion`. Sidewalks lifted or broken by tree roots are `streets`. Planting, pruning and removing trees is `trees`.
- **Water.** Sewers, catch basins, drainage and street flooding are `flooding`. Seawalls, bulkheads and shoreline protection are `coastal`. Water mains and hydrants are `water`.
- **Police.** Officers, precincts, vehicles and equipment are `police`. Programs and community relations are `prevent`. NYPD cameras are `cameras`. Traffic agents are `trafficenf`.
- **Housing.** NYCHA developments are `nycha`, including cameras and community centers at NYCHA. Inspections and enforcement are `codes`. Everything else about housing is `housing`.
- **The board itself.** A board's own office, staff, technology, budget and outreach are `boards`.

## Output

For each chunk, write one JSON object that maps every record id in the chunk to:

```json
{"topic": "<id>", "confidence": "high", "runner_up": "<id or empty string>"}
```

`confidence` is `high`, `medium` or `low`. `runner_up` is the next-best topic id when the call is close, otherwise an empty string. Use only the ids in the tables above.
