# Examination management system

## Project discription
   * this is the web based examination management system where examination will be created, schedul will be created and edited, and student can choose the schedule and see their result. 
## Tech Stack
   1. **Backend** - Flask 
   2. **Frontend** - jinja2, HTML, CSS, Bootstrap
   3. **Database** - SQLite with Flask SQLAlchemy ORM

## Key features
   1. **Admin** - 
      * this is pre-register user
      * can create,edit and remove course and examination
      * add, approve and remove examiners
      * view and manage all examination,courses,examiners,student,slots and booking

   2. **Examiners** -
      * can register but login after admin approval
      * can create and edit and remove examination slots
      * view and manage all assingned examination,number of student booked and pending evaluations
   3. **students** - 
      * view available examination slots and exam schedule
      * Book available slots and cancel before deadline
## server start
   - python run.py
   - and go to the http://127.0.0.1:5000