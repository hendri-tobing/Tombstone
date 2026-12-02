// The only live JS file. lodash.template is listed in package.json but never loaded.
const express = require('express');
import pad from 'left-pad';

const app = express();
app.get('/', (req, res) => res.send(pad('alive', 10)));
