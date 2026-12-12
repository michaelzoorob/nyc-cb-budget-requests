"""Topics for community board budget requests.

Each request gets one topic, grouped under DCP's seven policy areas. Topic names follow
DCP's own list of issues where one fits (the "most important issue" a board picks for
each policy area in its Statement of Community District Needs), so a page can set what
boards called most important beside what they asked for.

    topic_of(category, agency, rtype, title, explanation) -> topic id

The DCP request category decides first. Requests filed under an agency-only catch-all
("Other capital budget request for DEP") or a category no rule knows are read for
keywords in their title and explanation, and failing that get their agency's usual topic.
"""
import re

AREAS = [
    ("hhs", "Health care and human services"),
    ("yec", "Youth, education and child welfare"),
    ("pse", "Public safety and emergency services"),
    ("inf", "Core infrastructure, City services and resiliency"),
    ("hed", "Housing, economic development and land use"),
    ("trn", "Transportation and mobility"),
    ("prk", "Parks, culture and community facilities"),
]

# id, label, area, DCP issues it lines up with (the per-area "most important issue"
# picks and the top-three list), used to join boards' picks to their requests.
TOPICS = [
    ("health", "Health care and hospitals", "hhs", ["Health facilities", "Chronic disease prevention and management (diabetes, heart disease, etc.)", "Health care services"]),
    ("mental", "Mental health and substance use", "hhs", ["Mental health and substance abuse treatment and prevention programs"]),
    ("food", "Food access", "hhs", ["Access to healthy food and lifestyle programs"]),
    ("seniors", "Seniors", "hhs", ["Programs, services or facilities for seniors (incl. remote programming, cooling centers)", "Senior services"]),
    ("homeless", "Homelessness", "hhs", ["Services to reduce or prevent homelessness", "Homelessness"]),
    ("lowinc", "Low-income and vulnerable New Yorkers", "hhs", ["Services for low-income and vulnerable New Yorkers", "Services for domestic violence victims", "Services and communication for New Yorkers who are homebound/have disabilities", "Social services"]),
    ("pests", "Rats and pests", "hhs", ["Animal and pest control services"]),
    ("seats", "School seats and new schools", "yec", ["School and educational facilities (Capacity)", "Schools"]),
    ("schoolfix", "School building repairs and upgrades", "yec", ["School and educational facilities (Maintenance)", "Remote learning and technology"]),
    ("schoolprog", "School programs and staff", "yec", ["Educational attainment", "Support services for special needs youth (disabled, immigrant, non-English proficient, etc.)"]),
    ("childcare", "Child care and early childhood", "yec", []),
    ("afterschool", "After-school and youth programs", "yec", ["After school programs", "Youth and children's services"]),
    ("youthjobs", "Youth jobs and training", "yec", ["Youth workforce development and summer youth employment"]),
    ("welfare", "Foster care and child welfare", "yec", ["Community and/or home-based support services for families"]),
    ("police", "Police officers, precincts and equipment", "pse", ["General crime", "Public safety facilities (precinct, fire houses, etc.)", "Crime and Public Safety"]),
    ("cameras", "Security cameras", "pse", []),
    ("prevent", "Crime and violence prevention programs", "pse", ["Crime prevention programs", "Police-community relations"]),
    ("trafficenf", "Traffic enforcement", "pse", ["Traffic violations and enforcement"]),
    ("fire", "Fire, EMS and emergency management", "pse", ["Emergency service delivery (including rapid response)", "Emergency and disaster preparedness", "Fire safety", "Emergency and disaster response"]),
    ("sanitation", "Trash collection and cleanliness", "inf", ["Cleanliness/trash collection", "Trash removal and cleanliness"]),
    ("flooding", "Flooding and sewers", "inf", ["Water runoff and flooding", "Sewer capacity", "Street flooding"]),
    ("water", "Water mains and water quality", "inf", []),
    ("air", "Air quality, noise and odors", "inf", ["Air quality and pollution", "Noise pollution", "Environmental concerns affecting citizens", "Environmental health issues (noise, lead, respiratory illness, moisture, mildew, mold, etc.)"]),
    ("coastal", "Coastal protection and resiliency", "inf", ["Protective infrastructure (sea walls, flood walls, etc.)", "Preparedness for extreme weather events (incl. coastal flooding, heat waves, cold snaps, heavy wind and rain)", "Infrastructure resiliency"]),
    ("housing", "Affordable housing", "hed", ["Affordable housing creation", "Affordable housing preservation", "Housing support services (for tenants and homeowners)", "Affordable Housing"]),
    ("nycha", "Public housing (NYCHA)", "hed", ["Condition of public housing"]),
    ("codes", "Building and housing code enforcement", "hed", ["Building code and/or zoning enforcement"]),
    ("landuse", "Land use, zoning and landmarks", "hed", ["Land use and zoning", "Neighborhood preservation", "Land use trends"]),
    ("business", "Small business and commercial corridors", "hed", ["Commercial district revitalization", "Economic recovery and development"]),
    ("jobs", "Jobs, job training and adult education", "hed", ["Workforce development (including MWBE opportunities)", "Unemployment/Underemployment", "Unemployment"]),
    ("trafficsafety", "Traffic and pedestrian safety", "trn", ["Traffic safety and enforcement (cars, scooters, ebikes, etc.)", "Pedestrian safety (safer crossings, sidewalk management, etc.)", "Roadway and traffic design", "Traffic"]),
    ("streets", "Street reconstruction and repair", "trn", ["Roadway maintenance", "Street conditions (roadway maintenance)"]),
    ("lights", "Street lighting", "trn", ["Street lighting"]),
    ("plazas", "Plazas, greenways and streetscapes", "trn", ["Open space & street activation (Open Streets, Open Restaurants, plazas, etc.)"]),
    ("bikes", "Bike lanes and shared mobility", "trn", ["Bicycle network (bike lanes, signage, bike safety, etc.)"]),
    ("congestion", "Traffic congestion and parking", "trn", ["Traffic congestion", "Parking operations"]),
    ("buses", "Bus service", "trn", ["Bus service and quality (frequency, access, crowding, etc.)"]),
    ("subways", "Subway, rail and ferry service", "trn", ["Subway service and quality (frequency, access, crowding, etc.)", "Transit (buses & subways)"]),
    ("access", "Station accessibility (elevators and ramps)", "trn", ["Accessibility (ADA related compliance and infrastructure enhancements)"]),
    ("newparks", "New parks and open space", "prk", ["Insufficient park or open space", "Parks and open space"]),
    ("parkfix", "Park repairs and upgrades", "prk", ["Quality of parks and park facilities", "Park access and park facility access"]),
    ("parkcare", "Park maintenance, staff and safety", "prk", ["Park care and maintenance"]),
    ("parkprog", "Park and recreation programs", "prk", ["Access to and quality of park programming"]),
    ("trees", "Street trees and forestry", "prk", ["Street tree and forestry services (including street tree maintenance)"]),
    ("waterfront", "Waterfront access and piers", "prk", []),
    ("libraries", "Libraries", "prk", ["Library facilities and access"]),
    ("culture", "Arts and culture", "prk", []),
    ("community", "Community centers and facilities", "prk", ["Community facility access and programming"]),
    ("boards", "Community board staff and offices", "prk", ["Community board resources (offices, staff, and equipment)"]),
    ("other", "Other City services", "prk", []),
]
LABEL = {t[0]: t[1] for t in TOPICS}
AREA_OF = {t[0]: t[2] for t in TOPICS}

# Category rules, tried in order on the lowercased DCP category. A rule is (topic,
# regex) or (topic, regex, agency regex) when the same words mean different things at
# different agencies.
RULES = [
    # Parks
    ("trees", r"street tree|forestry|plant new street trees|tree pruning"),
    ("parkprog", r"programs? in parks|park programming|programs offered in parks|athletic programming|environmental education|recreational centers|specific type of program"),
    ("parkcare", r"park maintenance|parks? enforcement|security staff \(police or parks|equipment for maintenance|trash removal and cleanliness", r"park|dpr|recreation"),
    ("newparks", r"new or expanded park|new or expanded parks? or playground|new expansion to,? a building in a park|new or expanded parks facility"),
    ("parkfix", r"park safety through design|park or amenity|building in a park|park or playground|parks facility|park, building, or access|park facilities and access|renovate other site component", r"park|dpr|recreation"),
    # Transportation
    ("access", r"accessibility of transit|elevators|escalators"),
    ("subways", r"ferr(y|ies)"),
    ("buses", r"real time passenger information"),
    ("jobs", r"english for speakers|\besol\b|job search|connect to employment"),
    ("welfare", r"strengthen families"),
    ("prevent", r"community affairs officers"),
    ("police", r"shotspotter"),
    ("buses", r"bus service|select bus service|\bbus\b|bus pads"),
    ("subways", r"subway|transit infrastructure|transit service|train cleanliness|ferry"),
    ("lights", r"street lights?|street lighting"),
    ("bikes", r"bike lanes?|bike share|mobility options"),
    ("plazas", r"plazas|greenways|streetscape"),
    ("congestion", r"traffic congestion|parking operations|parking facilit"),
    ("streets", r"reconstruct streets|roadway maintenance|pothole|resurfac|sidewalks|curbs|pedestrian ramps|rehabilitate bridges|step streets|medians|retaining wall|other street assets|transportation infrastructure"),
    ("coastal", r"seawalls|bulkheads|resilien"),
    ("trafficsafety", r"traffic and pedestrian safety|traffic calming|traffic or pedestrian signals|traffic or parking studies|traffic improvement|signage or wayfinding|crossing guards"),
    # Police and public safety
    ("trafficenf", r"traffic enforcement"),
    ("cameras", r"surveillance|argus|security cameras", r"police|nypd"),
    ("prevent", r"crime prevention|community policing|train officers|specific crimes|nypd programs"),
    ("police", r"uniformed officers|precinct|nypd|patrol cars|school safety agents"),
    ("fire", r"\bfire|\bems\b|emergency vehicles|firefighters|emergency response|communication equipment|emergency management"),
    # Sanitation
    ("sanitation", r"litter basket|garbage|recycling|sanitation|cleaning|dumping|dirty sidewalk|canine waste|organics|compost|electronic waste|hazardous household waste|illegal posting|alternate street parking|vacant lot|dump-out|enforcement requests", r"sanitation|dsny"),
    # Environmental protection
    ("water", r"water main|water quality|hydrant"),
    ("air", r"air quality|noise complaints|odor complaints|noise"),
    ("flooding", r"sewer|catch basin|green infrastructure|stormwater|drainage|bluebelt|planned capital project"),
    # Housing and land use
    ("nycha", r"public housing|nycha"),
    ("codes", r"inspections to correct code|code enforcement|building inspectors|illegal conversions|housing oversight"),
    ("homeless", r"homeless|shelters|street outreach|rental assistance|sros\b"),
    ("housing", r"housing|rental subsid|tenant protection|loan programs to rehabilitate|hpd programs"),
    ("landuse", r"land use|zoning|landmark"),
    ("waterfront", r"waterfront"),
    ("youthjobs", r"summer youth employment|youth workforce|out-of-school youth|employment services for high school"),
    ("jobs", r"occupational skills|workforce development|job training|educational programs for adults|adult literacy|skills training"),
    ("business", r"commercial|business|storefront|merchant|bid formation|bid feasibility|mwbe|entrepreneur|clean space initiatives|graffiti|lab spaces|financing|commercial lease|key industries"),
    # Youth and education
    ("afterschool", r"after school|cornerstone|beacon|adolescent literacy|youth center"),
    ("childcare", r"child care|head start|early childhood|3-k|pre-k"),
    ("welfare", r"foster care|child welfare|preventive services and community based alternatives for youth|leaving foster care"),
    ("seats", r"new or expand an existing .*school|new school|school capacity"),
    ("schoolfix", r"renovate|technology upgrade|elementary school|middle or intermediate school|high school", r"education|doe|school construction|sca"),
    ("schoolprog", r"educational programs|teaching staff|non-teaching staff|teaching resources|school safety"),
    # Health and human services
    ("pests", r"pest control|rat population|rodent|mosquito"),
    ("mental", r"mental health|substance misuse|substance abuse"),
    ("food", r"food assistance|food stamps|snap|emergency food|nutrition"),
    ("seniors", r"senior|home care|home delivered meals|norc|elder|homebound|older adults|case management capacity|age in place"),
    ("health", r"health care facilit|chronic disease|\bstis\b|\bhiv\b|family planning|health and safety inspections|public health|health care"),
    ("lowinc", r"low-income|vulnerable new yorkers|domestic violence|social services|immigrant|legal services"),
    # Culture, libraries and boards
    ("libraries", r"librar"),
    ("culture", r"cultural|public art|\barts?\b"),
    ("boards", r"community board"),
    ("other", r"information technology goods"),
]
RULES = [(r[0], re.compile(r[1]), re.compile(r[2]) if len(r) > 2 else None) for r in RULES]
# Words in a board's own title (FY2026 on) that settle the topic whatever DCP category
# the board filed the request under, as (topic, title regex, agency regex or None).
TITLE_FIRST = [
    ("access", r"elevators?\b|escalators?\b", r"mta|transit"),
    ("childcare", r"\b3-?k\b|\bpre-?k\b|3 k for all|child ?care|head start|early childhood", None),
    ("mental", r"mental health|substance (use|abuse|misuse)|overdose|opioid", None),
    ("trafficenf", r"traffic enforcement|\btow(ing| pound| trucks?)\b", None),
    ("parkcare", r"horticultur|gardeners?\b|park workers|maintenance (workers|staff)\b", r"park|dpr|recreation"),
    ("streets", r"resurfac|repaving|potholes?", None),
]
TITLE_FIRST = [(t, re.compile(r), re.compile(a) if a else None) for t, r, a in TITLE_FIRST]
CATCH_ALL = re.compile(r"^other (capital|expense)( budget)? request( for \w+)?$")

# Keywords for catch-alls, tried in order on the title and explanation (lowercased).
KEYWORDS = [
    ("trees", r"street trees?|tree pits?|tree planting|pruning|stumps?\b|forestry"),
    ("access", r"\belevators?\b|\bada\b.*(station|subway)|accessib\w+ (station|subway)"),
    ("buses", r"\bbus(es)?\b|select bus|bus lane|bus shelter"),
    ("subways", r"subway|\btrain station|staten island railway|\bsir\b|ferr(y|ies)|lirr|metro-north"),
    ("lights", r"street ?lights?|lighting"),
    ("coastal", r"sea ?walls?|bulkheads?|shoreline|coastal|resilien|storm surge|flood walls?"),
    ("flooding", r"flood|sewers?|catch basins?|drainage|storm ?water|bluebelt|ponding|green infrastructure|combined sewer"),
    ("water", r"water mains?|water quality|hydrants?|water pressure"),
    ("air", r"air quality|noise|odors?|pollution|emissions"),
    ("pests", r"\brats?\b|rodents?|pest control|mosquito"),
    ("mental", r"mental health|substance (use|abuse|misuse)|overdose|addiction|opioid|psychiatric"),
    ("homeless", r"homeless|shelters?\b|street outreach|safe haven"),
    ("seniors", r"seniors?|older adults|elderly|aging|naturally occurring retirement"),
    ("nycha", r"nycha|public housing|housing authority"),
    ("codes", r"illegal conversions?|code enforcement|building inspectors?|inspections?\b.*violations"),
    ("housing", r"affordable housing|housing|tenants?|rent(al)? (assistance|subsid)|apartments"),
    ("landuse", r"rezoning|zoning|land use|landmark|historic district"),
    ("trafficenf", r"traffic enforcement|speed cameras?|red light cameras?"),
    ("cameras", r"cameras?\b"),
    ("prevent", r"violence (interruption|prevention)|cure violence|crisis management|gang|crime prevention"),
    ("fire", r"firehouse|fire department|fdny|\bems\b|ambulance|emergency management|emergency preparedness"),
    ("police", r"police|nypd|precinct|officers?\b"),
    ("sanitation", r"litter|garbage|trash|sanitation|recycling|dumping|composting|organics|street cleaning|dsny"),
    ("libraries", r"librar"),
    ("culture", r"cultural|museum|theat(er|re)|\barts?\b|artists?|murals?"),
    ("seats", r"overcrowd|school seats|new school|school capacity|annex|addition to (p\.?s\.?|i\.?s\.?|school)"),
    ("childcare", r"child ?care|day ?care|3-k|pre-k|head start|early childhood"),
    ("afterschool", r"after[- ]school|youth programs?|youth centers?|cornerstone|beacon"),
    ("youthjobs", r"summer youth|syep|youth employment|youth workforce|internships?"),
    ("schoolfix", r"school.*(renovat|upgrade|air condition|hvac|roof|gym|auditorium|bathroom|science lab|playground|elevator)|(renovat|upgrade|air condition|hvac|roof).*school|smart boards?|laptops?|technology"),
    ("schoolprog", r"schools?\b|students?|teachers?|literacy|stem\b|special education|guidance counselors?"),
    ("waterfront", r"waterfront|piers?\b|esplanade"),
    ("newparks", r"new park|acquire.*(park|open space)|open space|land for a park|new playground"),
    ("parkcare", r"park (maintenance|workers|staff|enforcement)|\bpep\b|gardeners?|maintenance workers|city parks workers"),
    ("parkprog", r"programs? in (the )?parks?|recreation programs?|rec(reation)? cent(er|re) programs?"),
    ("parkfix", r"\bparks?\b|playgrounds?|comfort stations?|restrooms?|ball ?fields?|courts?\b|pools?\b|recreation cent(er|re)s?"),
    ("bikes", r"bike lanes?|bicycle|citi ?bike|e-?scooters?"),
    ("plazas", r"plazas?|greenways?|open streets?|streetscape"),
    ("congestion", r"congestion|parking"),
    ("trafficsafety", r"traffic|speed (humps?|bumps?)|signals?|crosswalks?|pedestrian|vision zero|intersection"),
    ("streets", r"reconstruct|resurfac|potholes?|roadway|sidewalks?|curbs?|step streets?|bridges?|retaining walls?|street (repair|conditions)"),
    ("jobs", r"job training|workforce|employment|unemploy"),
    ("business", r"small business|businesses|commercial|merchants?|storefronts?|business improvement district|\bbid\b"),
    ("food", r"food|pantries|pantry|hunger|meals"),
    ("health", r"health|hospital|clinic|medical|asthma|diabetes"),
    ("lowinc", r"low-income|immigrants?|domestic violence|legal services|disabilit|benefits|poverty|translation|language access"),
    ("boards", r"community board"),
    ("community", r"community cent(er|re)|community facilit|multi-service"),
]
KEYWORDS = [(t, re.compile(r)) for t, r in KEYWORDS]

# Each agency's usual topic as (capital, expense), and the topics its catch-all requests
# may take from keywords (an agency's catch-all is about that agency's work).
AGENCY = [
    (r"parks", ("parkfix", "parkcare"), "newparks parkfix parkcare parkprog trees waterfront coastal plazas community"),
    (r"transportation", ("streets", "trafficsafety"), "streets trafficsafety lights bikes plazas congestion buses subways coastal"),
    (r"police", ("police", "police"), "police cameras prevent trafficenf trafficsafety"),
    (r"sanitation", ("sanitation", "sanitation"), "sanitation"),
    (r"environmental protection", ("flooding", "flooding"), "flooding water air coastal"),
    (r"health & mental|health and mental", ("health", "health"), "health mental food pests air"),
    (r"school construction", ("seats", "seats"), "seats schoolfix"),
    (r"education", ("schoolfix", "schoolprog"), "seats schoolfix schoolprog childcare afterschool"),
    (r"aging", ("seniors", "seniors"), "seniors"),
    (r"housing preservation", ("housing", "housing"), "housing codes homeless"),
    (r"mta|transit", ("subways", "subways"), "subways buses access"),
    (r"youth", ("afterschool", "afterschool"), "afterschool youthjobs jobs lowinc prevent community"),
    (r"economic development", ("waterfront", "business"), "waterfront business jobs subways coastal plazas culture"),
    (r"fire", ("fire", "fire"), "fire"),
    (r"housing authority", ("nycha", "nycha"), "nycha"),
    (r"human resources", ("lowinc", "lowinc"), "lowinc food homeless jobs"),
    (r"small business", ("business", "business"), "business jobs"),
    (r"librar", ("libraries", "libraries"), "libraries"),
    (r"cultural|media", ("culture", "culture"), "culture"),
    (r"city planning", ("landuse", "landuse"), "landuse"),
    (r"homeless", ("homeless", "homeless"), "homeless"),
    (r"buildings", ("codes", "codes"), "codes"),
    (r"hospitals", ("health", "health"), "health mental"),
    (r"citywide administrative", ("boards", "boards"), "boards community other"),
    (r"children's services", ("welfare", "welfare"), "welfare childcare"),
    (r"technology|telecommunication", ("other", "other"), "other boards"),
    (r"landmarks", ("landuse", "landuse"), "landuse"),
    (r"criminal justice|district attorney", ("prevent", "prevent"), "prevent"),
    (r"emergency management", ("fire", "fire"), "fire coastal"),
    (r"consumer", ("lowinc", "lowinc"), "lowinc business"),
]
AGENCY = [(re.compile(a), t, set(k.split())) for a, t, k in AGENCY]


def agency_info(agency, rtype):
    """(usual topic, topics its catch-alls may take); unknown agencies (OMB, Other) may
    take any topic."""
    a = (agency or "").lower()
    for rx, (cap, exp), allowed in AGENCY:
        if rx.search(a):
            return (cap if rtype == "Capital" else exp), allowed
    if "management" in a and "budget" in a:
        return "boards", None
    return "other", None


def topic_of(category, agency, rtype, title="", explanation="", how=False):
    """The topic id for one request (with how it was decided when how=True)."""
    cat = " ".join(str(category or "").lower().split())
    cat = re.sub(r"\s*\((capital|expense|nypl|bpl|ql)\)$", "", cat)
    ag = (agency or "").lower()
    ttl = " ".join(str(title or "").lower().split())
    if ttl and ttl != cat:                          # a board's own title (FY2026 on)
        for t, rx, arx in TITLE_FIRST:
            if rx.search(ttl) and (arx is None or arx.search(ag)):
                return (t, "title") if how else t
    if cat and not CATCH_ALL.match(cat):
        for t, rx, arx in RULES:
            if rx.search(cat) and (arx is None or arx.search(ag)):
                return (t, "category") if how else t
    usual, allowed = agency_info(agency, rtype)
    text = " ".join(f"{title} {str(explanation)[:600]}".lower().split())
    for t, rx in KEYWORDS:
        if (allowed is None or t in allowed) and rx.search(text):
            return (t, "keyword") if how else t
    return (usual, "agency") if how else usual
