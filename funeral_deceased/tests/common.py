# What a website adds to its pages, and private pages must leave out.
TRACKER_MARKERS = (
    'G-FUNERALTEST',
    'plausible_script',
    'funeral-custom-head',
    'funeral-custom-footer',
    'website_cookies_bar',
)


def enable_website_trackers(env):
    env.ref('base.default_website').write({
        'google_analytics_key': 'G-FUNERALTEST',
        'plausible_shared_key': 'funeral-test-key',
        'plausible_site': 'example.test',
        'custom_code_head': '<script>/* funeral-custom-head */</script>',
        'custom_code_footer': '<script>/* funeral-custom-footer */</script>',
        'cookies_bar': True,
    })
