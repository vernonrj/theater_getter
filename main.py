from argparse import ArgumentParser
from dataclasses import dataclass
from datetime import datetime, timedelta
import time

from bs4 import BeautifulSoup
import requests

@dataclass
class Movie:
    title: str
    link: str
    showtime: datetime

def main():
    matches = make_parser().parse_args()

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
    p_coming_soon = h2_coming_soon.find_next('p').find_all('a')
    movie_links += [t['href'] for t in p_coming_soon]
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
    pass

if __name__ == '__main__':
    main()