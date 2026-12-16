
# EtymoloTree

EtymoloTree is a static webapp which allows users to visually track the origins of words ("Etymology-Tree" - a (semi) tree-graph representation of the relations between different words). The webapp fetches etymology data from lexvo.com and constructs an origin tree from these relations.

![Demo image showing the search interface of the webapp](assets/demo-search.png)
*Demo image showing the search interface of the webapp*

## Features

For now, only a proof of concept for querying the database for input values has been implemented.

- Search database for a word
- Select search language (dropdown or text input filtering)
- Display etymology knowledge from database as results table.

## Usage

- The user enters a word in the *Word* text input. When clicking *Enter* or the *Search* button, the webapp will query the etymology database and display the results.
- The user can select the language of the word either by inputting a language into the *Find a language* input, which will filter the languages availiable in the database for the input text, or by manually selecting a language from the dropdown menu under *Language*.

![Demo image showing the entered word "Spain" and the top of the results](assets/demo-result1.png)
*Demo image showing the entered word "Spain" and the top of the results*

## Results

- Upon entering a search word, the webapp will query the database for the matching word while displaying a "Loading" message.
- Results will then be shown in a table format, similar to how they can be found in the [database access](http://www.lexvo.com). The user can scroll down to view the complete table.
  - This table will contain a list of words which are in some way related to the search word in the right column, with their type of relation shown in the left column, as well as information on the lexical category and pronounciation of the word.
  - All related words contain a link to their page in the database.
  - Note that this webapp only displays data found in the database. Content shown may not be complete or correct.

![Demo image showing the results table](assets/demo-result2.png)
*Demo image showing the results table*

## Database

All credit for compiling the database of etymological information goes to [lexvo.com](http://www.lexvo.com) by Gerard de Melo. This webapp only displays and formats information found there and would not be possible without such an incredible data source.

## Technical details

For further information on technical implementation details, refer to [ARCHITECTURE.md](ARCHITECTURE.md).
