{%- macro texte_rubrique(section) -%}
{% if section.titre %}{{ section.titre }}
{% endif %}
{% for ligne in section.lignes %}{{ ligne }}
{% endfor %}
{% for sous in section.sous %}{{ texte_rubrique(sous) }}
{% endfor %}
{%- endmacro -%}

PLACENTA GÉMELLAIRE
{% for rubrique in placenta_gemellaire_bloc(placenta_gemellaire, avec_clinique=true).sous %}
{{ texte_rubrique(rubrique) }}
{% endfor %}
