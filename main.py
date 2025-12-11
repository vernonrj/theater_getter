from argparse import ArgumentParser
from dataclasses import dataclass
from datetime import date, datetime, timedelta
import logging
import time

from bs4 import BeautifulSoup
import requests

@dataclass
class Movie:
    title: str
    link: str
    showtime: datetime

LOGGER = logging.getLogger('main')

def main():
    matches = make_parser().parse_args()
    logging.basicConfig()
    LOGGER.info("fetching cinemagic movies")
    cinemagic_movies: list[Movie] = fetch_cinemagic()
    LOGGER.info("fetching clinton street theater movies")
    clinton_movies: list[Movie] = fetch_clinton()
    LOGGER.info("sorting movies by day...")
    all_movies = sorted(cinemagic_movies + clinton_movies,
                        key=lambda m: m.showtime)
    for each_movie in all_movies:
        print(each_movie)

def make_parser() -> ArgumentParser:
    """makes the parser"""
    parser = ArgumentParser()
    return parser

def fetch_cinemagic() -> list[Movie]:
    """fetches the movies from cinemagic"""
    response = requests.get("https://tickets.thecinemagictheater.com/now-showing")
    response.raise_for_status()
    soup = BeautifulSoup(response.content, 'html.parser')
    # first get the "now showing" links
    h2_now_showing = soup.find('h2', string='Now Showing')
    p_now_showing = h2_now_showing.find_next('p').find_all('a')
    # "Now Showing" section is structured as: <a href="">Movie Name</a> | <a href="">Movie Time</a>
    # We just want the first set of links (the movie name, and link to movie)
    # so we drop the second links, which contain /checkout/ in their url
    soup_links = [p for p in p_now_showing if '/checkout/' not in p['href']]
    movie_links: list[str] = [t['href'] for t in soup_links]
    # now get the "coming soon" links
    h2_coming_soon = soup.find('h2', string='Coming Soon')
    a_coming_soon = h2_coming_soon.find_next('p').find_all('a')
    movie_links += [t['href'] for t in a_coming_soon]
    assert movie_links, "no movies found. are there no upcoming movies?"
    # finally, turn all these links into movie showtimes
    movies = []
    for each_link in movie_links:
        time.sleep(1.0)
        movies.extend(cinemagic_link_to_movie(each_link))
    return movies

def cinemagic_link_to_movie(url: str) -> list[Movie]:
    """turns a url link to a cinemagic movie into a list of showtimes"""
    response = requests.get(url)
    response.raise_for_status()
    soup = BeautifulSoup(response.content, 'html.parser')
    name = soup.find('h1', itemprop='name').text
    times_h1 = soup.find('h1', string='Showtimes')
    times_a = times_h1.find_all_next('a')
    showtimes = (t.text for t in times_a)
    def convert_date(date_str: str) -> datetime:
        """converts the date with format like 'December 9, 4:45 pm' into a datetime object"""
        now = datetime.now()
        datetime_str = f"{now.year} {date_str}" # add the year to the string
        showtime = datetime.strptime(datetime_str, "%Y %B %d, %I:%M %p")
        # check to see if we're getting a year rollover.
        # (assume that they won't show movies 90 days in the past)
        if showtime < now and (showtime + timedelta(days=90) < now):
            # showtime is happening in a new year
            datetime_str = f"{now.year + 1} {date_str}" # add the year to the string
            showtime = datetime.strptime(datetime_str, "%Y %B %d, %I:%M %p")
        return showtime
    showdates = (convert_date(s) for s in showtimes)
    return [Movie(title=name, link=url, showtime=d) for d in showdates]


def fetch_clinton() -> list[Movie]:
    """fetches the movies from clinton street theater"""
    response = requests.get("https://cstpdx.com/schedule/month", headers={'User-Agent': "hello"})
    response.raise_for_status()
    soup = BeautifulSoup(response.content, 'html.parser')
    # the monthly calendar seems to be organized into <article> tags, one for each movie
    articles = soup.find_all('article', {'class': "tribe-events-calendar-month-mobile-events__mobile-event"})
    assert articles, "no articles found (the thing that should contain movies). are there no upcoming movies?"
    movies = []
    for each_article in articles:
        dt = date.fromisoformat(each_article.find('time', datetime=True)['datetime'])
        # each article contains a <time datetime=""> for the movie date, but this doesn't contain the time.
        # for this we use the span, with text like "Sunday, November 30 @ 1:00 PM"
        timespan = each_article.find('span', {'class': 'tribe-event-date-start'})
        try:
            # sometimes they put the year into the date
            showtime = datetime.strptime(timespan.text, '%B %d, %Y @ %I:%M %p')
        except ValueError:
            # and sometimes they don't put the year in the date!
            # in that case, we prepend the year to the string, so leap years are parsed correctly (or so python says...)
            showtime = datetime.strptime(f"{dt.year} {timespan.text}", '%Y %A, %B %d @ %I:%M %p')
        # the title and link are much easier to dig out than the time, at least
        a_link = each_article.find('a')
        href = a_link['href']
        try:
            title = a_link['title']
        except KeyError:
            # sometimes this is under a different name
            title = a_link['aria-label']
        movies.append(Movie(title=title, link=href, showtime=showtime))
    return movies

if __name__ == '__main__':
    main()