import re

# Special lipid species name
# Case (0): Triple parenthesis
#   - 'TG (18:1)(18:1)(18:2 ) ) or ( ( 18:1)(18:0)(18:3 ) or ( 18:1)(16:0)(20:3))'
#   - 'TG (16:0)(18:0)(20:3 ) ) or ( ( 16:0)(16:0)(22:3))'
# Case (1): Doble parenthesis
#   - 'TG (O- 60:2) (20:5)'
#   - 'TG (60:8/O- 60:1) (20:5)'
# Case (2): Simple parenthesis
#    - 'PC(O- 40:2)'
# Case (3): Non-parentehis
#   - 'CE 22:5'
# Case (4): With slashes
# - 'TG (60:8/O- 60:1) (20:5)'
# - 'TG (O- 58:1/58:8) (20:5)'

rgx_cases = [
  re.compile(r'([a-zA-Z]+)(-[a-zA-Z]+)?\((\d+:\d+)\)\((\d+:\d+)\)\((\d+:\d+)\)'),
  re.compile(r'([a-zA-Z]+)(-[a-zA-Z]+)?\((O-)?(\d+:\d+)\)\((\d+:\d+)\)'),
  re.compile(r'([a-zA-Z]+)(-[a-zA-Z]+)?\((O-)?(\d+:\d+)\)'),
  re.compile(r'([a-zA-Z]+)(-[a-zA-Z]+)?(\d+:\d+)'),
  re.compile(r'([a-zA-Z]+)(-[a-zA-Z]+)?\((O-)?(\d+:\d+)\/(O-)?(\d+:\d+)\)')
]

pattern = re.compile(r'(\d+):(\d+)')

def compose_familyname(name, subname):
  return name + (subname if subname is not None else '')

def match_lipidspecie(_name):
  name = _name.replace(' ', '')

  # Case (0)
  matched = rgx_cases[0].match(name)
  if matched:
    carbon_length = 0
    unsaturations = 0

    for i in range(3, 6):
      carbon_length += int(pattern.match(matched.group(i)).group(1))
      unsaturations += int(pattern.match(matched.group(i)).group(2))

    return {
        'family_name': compose_familyname(matched.group(1), matched.group(2)),
        'carbon_length': carbon_length,
        'unsaturations': unsaturations
    }

  # Case(1)
  matched = rgx_cases[1].match(name)
  if matched:
    carbon_length = int(pattern.match(matched.group(4)).group(1))
    unsaturations = int(pattern.match(matched.group(4)).group(2))

    return {
        'family_name': compose_familyname(matched.group(1), matched.group(2)),
        'carbon_length': carbon_length,
        'unsaturations': unsaturations
    }

  # Case(2)
  matched = rgx_cases[2].match(name)
  if matched:
    carbon_length = int(pattern.match(matched.group(4)).group(1))
    unsaturations = int(pattern.match(matched.group(4)).group(2))

    return {
        'family_name': compose_familyname(matched.group(1), matched.group(2)),
        'carbon_length': carbon_length,
        'unsaturations': unsaturations
    }

  # Case(3)
  matched = rgx_cases[3].match(name)
  if matched:
    carbon_length = int(pattern.match(matched.group(3)).group(1))
    unsaturations = int(pattern.match(matched.group(3)).group(2))

    return {
        'family_name': compose_familyname(matched.group(1), matched.group(2)),
        'carbon_length': carbon_length,
        'unsaturations': unsaturations
    }

  # Case(4)
  matched = rgx_cases[4].match(name)
  if matched:
    carbon_length = int(pattern.match(matched.group(4)).group(1))
    unsaturations = int(pattern.match(matched.group(4)).group(2))

    return {
        'family_name': compose_familyname(matched.group(1), matched.group(2)),
        'carbon_length': carbon_length,
        'unsaturations': unsaturations
    }

  return None